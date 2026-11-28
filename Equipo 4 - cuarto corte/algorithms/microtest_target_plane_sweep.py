import numpy as np
p=0.12; v=p*np.sqrt(3)/2
pos=np.array([[.5*p,v],[1.5*p,v],[2.5*p,v],[3.5*p,v],[0,2*v],[p,2*v],[2*p,2*v],[3*p,2*v],
 [.5*p,3*v],[1.5*p,3*v],[2.5*p,3*v],[3.5*p,3*v],[0,4*v],[p,4*v],[2*p,4*v],[3*p,4*v]])
pos=np.c_[pos,np.zeros(16)]; pos-=pos.mean(0)
t=np.arange(0,25,0.4)
def run(q1lim,q2lo,q2hi,Z=.4):
    S=0;SF=set();errs=[];n1=n2=0;prev=np.zeros(16)
    for k,tt in enumerate(t):
        tgt=np.array([.15*np.cos(.3*tt),.15*np.sin(.3*tt),Z])
        for i in range(16):
            d=tgt-pos[i];u=d/np.linalg.norm(d)
            q2=np.arcsin(np.clip(u[0],-1,1)); q1=np.arctan2(-u[1],u[2])
            c1=np.clip(q1,-np.deg2rad(q1lim),np.deg2rad(q1lim)); c2=np.clip(q2,np.deg2rad(q2lo),np.deg2rad(q2hi))
            n1+=c1!=q1; n2+=c2!=q2
            if c1!=q1 or c2!=q2: S+=1;SF.add(k)
            r=np.array([np.sin(c2),-np.cos(c2)*np.sin(c1),np.cos(c1)*np.cos(c2)])
            errs.append(np.degrees(np.arccos(np.clip(r@u,-1,1))))
    e=np.array(errs).reshape(len(t),16)
    return dict(frames=len(t),states=S,satframes=len(SF),n1=n1,n2=n2,mean=e.mean(),max=e.max(),std_frame_mean=e.std(1,ddof=1).mean(),med=np.median(e),p95=np.percentile(e,95))
print(run(45,-45,45))
print(run(20,-20,20))
print(run(20,-20,(2000-1780)/11.6667))
print('---z sweep')
def need(z,R=.15):
    mx1=mx2=0
    for tt in t:
        tgt=np.array([R*np.cos(.3*tt),R*np.sin(.3*tt),z])
        for i in range(16):
            u=(tgt-pos[i]);u/=np.linalg.norm(u)
            mx2=max(mx2,abs(np.degrees(np.arcsin(u[0])))); mx1=max(mx1,abs(np.degrees(np.arctan2(-u[1],u[2]))))
    return mx1,mx2
for z in (.4,.6,.7,.8,.9,1.0):
    print(z,[round(x,1) for x in need(z)])
print('R=.05',[ [round(x,1) for x in need(z,.05)] for z in (.4,.5,.6)])
print("z1.1",run(20,-20,(2000-1780)/11.6667,1.1)); print("z1.0",run(20,-20,(2000-1780)/11.6667,1.0))
