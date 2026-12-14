# Copyright 2026 Whisper Notes
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Static Conformer graph for the public Cohere Transcribe 2 Nano checkpoint.

BCT is represented as [1,C,1,T]. Matmul is confined to attention. RMS uses
a power of two rescaling before multiplication with epsilon adjusted exactly.
"""
from weights import EPS, BN_EPS, D, HEADS, H, FF, np, rope, require


def build(mb, read, mel, start, end, data, mask, norm='scaled', attention='manual', precision=np.float16):
    T = (mel+7)//8
    def cast(x):
        a = np.asarray(x,dtype=precision)
        require(np.isfinite(a).all(), 'nonfinite converted constant')
        return np.ascontiguousarray(a) if a.ndim else a[()]
    def constant(x):
        return mb.const(val=cast(x))
    def add(x,y):
        return mb.add(x=x,y=y)
    def mul(x,y):
        return mb.mul(x=x,y=y)
    def r(x,*shape, name=None):
        return mb.reshape(x=x,shape=list(shape),**({'name':name} if name else {}))
    def tr(x,*axes):
        return mb.transpose(x=x,perm=list(axes))
    def cat(w):
        return np.concatenate(w,axis=0)
    def split(x,axis,parts):
        return mb.split(x=x,axis=axis,split_sizes=list(parts))
    def conv(x, w, b=None, *, stride=1, py=0, px=0, groups=1):
        if w.ndim == 2:
            w = w[:,:,None,None]
        if w.ndim == 3:
            w = w[:,:,None,:]
        return mb.conv(x=x,weight=cast(w),strides=[stride,stride],
                       pad_type='custom',pad=[py,py,px,px],groups=groups,
                       **({'bias':cast(b)} if b is not None else {}))
    def wb(key):
        return read(key+'.weight'),read(key+'.bias')
    def rms(x, gain, axis, scale):
        # fp32 epsilon is supported independently of x since iOS17. Avoid x**2.
        if norm == 'fp32':
            x = mb.cast(x=x,dtype='fp32')
            scale = 1.
        elif norm == 'unsafe':
            scale = 1.
        if scale != 1.:
            x = mul(x, cast(scale))
        var = mb.reduce_mean(x=mul(x,x), axes=[axis], keep_dims=True)
        inv = mb.rsqrt(x=var,epsilon=np.float32(EPS * scale * scale))
        x = mul(x,inv)
        if norm == 'fp32':
            x = mb.cast(x=x,dtype='fp16')
        return mul(x,cast(gain))
    def subsample(features,m):
        x = mul(r(features,1,1,mel,128), r(m,1,1,mel,1))
        t = mel
        for i in (0,2,3,5,6):
            s = 2 if i in (0,2,5) else 1
            x = conv(x,*wb('pre_encode.conv.'+str(i)),stride=s,py=s-1,px=s-1,
                     groups=256 if i in (2,5) else 1)
            if s == 2:
                # Prefix 0/1 mask. No summation of lengths in half precision.
                m = mb.slice_by_index(x=m,begin=[0,0],end=[1,t],stride=[1,2])
                t = (t+1)//2
                spatial_mask = r(m,1,1,t,1)
            x = mul(x,spatial_mask)
            if i in (0,3,6):
                x = mb.silu(x=x)
        require(t == T, 'subsampler length')
        x = r(tr(x,0,1,3,2),1,4096,1,T)
        return conv(x,*wb('pre_encode.out')),m
    def ffn(x,p):
        wg,bg=wb(p+'gate_proj')
        wu,bu=wb(p+'up_proj')
        y = conv(x,cat((wg,wu)),cat((bg,bu)))
        u,v = split(y,1,(FF,FF))
        w,b = wb(p+'down_proj')
        # Fold the constant Macaron residual multiplier into the last affine.
        return conv(mul(mb.silu(x=u),v),w*.5,b*.5)
    def attn(x,p):
        # Normalize Q,K in one operation across D, then rotate each head.
        w = [read(p+'linear_'+k+'.weight') for k in ('q','k','v')]
        qk,v = split(conv(x,cat(w)),1,(2*H,H))
        qk = r(qk,1,2*HEADS,D,T)
        gain = np.stack([read(p+k+'_norm.weight') for k in ('q','k')])
        if attention=='manual':
            gain[0] *= D**-.5
        qk = rms(qk,np.repeat(gain,HEADS,axis=0)[None,:,:,None],2,64.)
        u,w = split(qk,2,(D//2,D//2))
        rotated = mb.concat(values=[w,u],axis=2)
        q,k = split(add(mul(qk,cos),mul(rotated,signed_sin)),1,(HEADS,HEADS))
        v = r(v,1,HEADS,D,T)
        if attention == 'sdpa':
            z = mb.scaled_dot_product_attention(query=tr(q,0,1,3,2),key=tr(k,0,1,3,2),
                value=tr(v,0,1,3,2),attn_mask=bias)
            z = tr(z,0,1,3,2)
        else:
            p_att = mb.matmul(x=q,y=k,transpose_x=True)
            prob = mb.softmax(x=add(p_att,bias),axis=-1)
            z = mb.matmul(x=v,y=prob,transpose_y=True)
        return conv(r(z,1,H,1,T),*wb(p+'linear_out'))
    def channel_conv(x,p):
        left,right = split(conv(x,*wb(p+'pointwise_conv1')),1,(H,H))
        y = mul(mul(left,mb.sigmoid(x=right)),frame)
        # BatchNorm running statistics in inference mode. Fold in float32.
        bn = p+'batch_norm.'
        scale = read(bn+'weight') / np.sqrt(read(bn+'running_var') + BN_EPS)
        w,b = wb(p+'depthwise_conv')
        w = w*scale[:,None,None]
        b = (b-read(bn+'running_mean'))*scale+read(bn+'bias')
        y = conv(y,w,b,px=4,groups=H)
        return conv(mb.silu(x=y),*wb(p+'pointwise_conv2'))
    def bth(x,name):
        return r(tr(x,0,3,2,1),1,T,H,name=name)
    def in_type(x):
        return mb.cast(x=x,dtype='fp16' if precision is np.float16 else 'fp32')
    m = in_type(mask)
    if start == 0:
        hidden,m = subsample(in_type(data),m)
    else:
        hidden = r(tr(data,0,2,1),1,H,1,T)
    frame = r(m,1,1,1,T)
    bias = mul(add(frame,cast(-1.)),cast(32768.))
    cos,signed_sin = map(constant,rope(T))
    taps = {}
    for i in range(start,end):
        prefix = f'layers.{i}.'
        def pre(x,key):
            # Keep tiny early values away from underflow and the large
            # activations in the final blocks away from half overflow.
            s = 8. if i == 0 else 1. if i < 12 else .25 if i < 19 else .0625
            return rms(x,read(prefix+'norm_'+key+'.weight')[None,:,None,None],1,s)
        hidden = add(hidden,ffn(pre(hidden,'feed_forward1'),prefix+'feed_forward1.'))
        hidden = add(hidden,attn(pre(hidden,'self_att'),prefix+'self_attn.'))
        hidden = add(hidden,channel_conv(pre(hidden,'conv'),prefix+'conv.'))
        hidden = add(hidden,ffn(pre(hidden,'feed_forward2'),prefix+'feed_forward2.'))
        if i in (8,18):
            label = 'timestamp_hidden' if i==8 else 'boundary_hidden'
            taps[label] = bth(hidden,label)
    label = 'hidden_out'
    if end == 24:
        hidden = rms(hidden,read('final_norm.weight')[None,:,None,None],1,.0625)
        label = 'encoder_hidden'
    return {label:bth(hidden,label), **taps}
