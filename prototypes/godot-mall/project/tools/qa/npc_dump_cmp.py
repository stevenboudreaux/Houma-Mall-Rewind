import json,math,sys
L=lambda n: json.load(open('/home/user/work/e_%s.json'%n))
B=["Hips","Spine","Spine2","Neck","Head","LeftUpLeg","RightUpLeg","LeftLeg","LeftFoot","RightFoot","LeftShoulder","LeftArm","RightArm","LeftHand","RightHand"]
jo=json.load(open('/home/user/work/stub/npc/anims.orig.json'))['clips']; jc=json.load(open('/home/user/work/stub/npc/anims.cp.json'))['clips']
same=[k for k in jo if k in jc and jo[k].get('src')==jc[k].get('src')]
rb=[k for k in jc if str(jc[k].get('src','')).startswith('rocketbox:')]
def ang(a,b):
    d=abs(sum(x*y for x,y in zip(a[:4],b[:4]))); return math.degrees(2*math.acos(min(1,d)))
def cmp(x,y,clips,label):
    X=L(x);Y=L(y); out=[]
    for grp in (["Hips","Spine","Spine2","Neck","Head"],["LeftUpLeg","RightUpLeg","LeftLeg","LeftFoot","RightFoot"],["LeftShoulder","LeftArm","RightArm","LeftHand","RightHand"]):
        es=[(ang(fa[B.index(b)],fb[B.index(b)]),c) for c in clips for fa,fb in zip(X[c],Y[c]) for b in grp]
        m=max(es); out.append('mean %4.1f max %4.1f (%s)'%(sum(e for e,_ in es)/len(es),m[0],m[1]))
    print('%-58s trunk %s | legs %s | arms %s'%(label,*out))
if __name__=='__main__':
    cmp('truth','mx_cur',same,'Mixamo body now')
    cmp('truth','mx_newlib_oldrig',same,'Mixamo body, fixed library, old rig')
    cmp('truth','mx_new',same,'Mixamo body, fixed library, new rig')
    cmp('truth','rb_cur',same,'Realistic body now')
    cmp('truth','rb_new',same,'Realistic body fixed')
    cmp('rb_new','mx_cur',rb,'Rocketbox clips: Mixamo body now vs realistic')
    cmp('rb_new','mx_new',rb,'Rocketbox clips: Mixamo body new rig vs realistic')
