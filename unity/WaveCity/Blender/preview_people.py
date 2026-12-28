"""Renders the people with the baked motion. Usage: preview_people.py <Assets/WaveCity/Resources> <out.png> all / name,name,..."""
import bpy,sys,struct,os,math
from mathutils import Quaternion,Matrix,Vector
R=sys.argv[1]; out=sys.argv[2]; mode=sys.argv[3]
sys.path.insert(0,R+'/../../../Blender')
D=open(R+'/Data/people_anim.bytes','rb').read(); o=0
def rd(f):
    global o; v=struct.unpack_from('<'+f,D,o); o+=struct.calcsize('<'+f); return v
_,nc,nb=rd('4sii'); clips={}
for _ in range(nc):
    l,=rd('i'); nm=D[o:o+l].decode(); o+=l; n,fps,tr=rd('iff'); F=[]
    for i in range(n):
        p=rd('fff'); F.append((p,[Quaternion([v/32767 for v in rd('4h')]) for _ in range(nb)]))
    fing=[Quaternion([v/32767 for v in rd('4h')]) for _ in range(30)]; clips[nm]=(F,fing)
assert o==len(D)
T=open(R+'/Data/people.txt').read().split('\n'); BODY=T[1][5:].split('|'); FI=T[2][8:].split('|'); npc={}
for i,l in enumerate(T):
    if l.startswith('NPC '):
        q=l.split(); v=[float(x) for x in T[i+1].split()[1:]]; npc[q[1]]=(q[2],q[3],float(q[4]),[Quaternion(v[k:k+4]) for k in range(0,len(v),4)])
mt={l.split('|')[0]:l.strip().split('|') for l in open(R+'/Data/people_materials.txt')}
bpy.ops.wm.read_factory_settings(use_empty=True)
def img(n,nc=False):
    for e in('.jpg','.png'):
        if os.path.exists(R+'/Textures/'+n+e):
            im=bpy.data.images.load(R+'/Textures/'+n+e,check_existing=True)
            if nc: im.colorspace_settings.name='Non-Color'
            return im
def dedupe(o):
    import bmesh
    k={i for i,s in enumerate(o.material_slots) if 'opacity' in s.material.name}
    if not k: return
    b=bmesh.new(); b.from_mesh(o.data); seen={}; kill=[]; P=[f for f in b.faces if f.material_index in k]; c=sum((f.calc_center_median() for f in P),Vector())/len(P)
    for f in P:
        q=tuple(sorted(tuple(round(x,4) for x in v.co) for v in f.verts)); g=seen.get(q)
        if g is None: seen[q]=f; continue
        d=lambda h:(h.calc_center_median()-c).dot(h.normal)
        if d(f)>d(g): kill.append(g); seen[q]=f
        else: kill.append(f)
    bmesh.ops.delete(b,geom=kill,context='FACES_ONLY'); b.to_mesh(o.data); b.free()
def mat(m):
    d=mt[m.name.split('.')[0]]; m.use_nodes=True; t=m.node_tree; t.nodes.clear(); b=t.nodes.new('ShaderNodeBsdfPrincipled'); ou=t.nodes.new('ShaderNodeOutputMaterial'); t.links.new(b.outputs[0],ou.inputs[0])
    b.inputs['Roughness'].default_value=1-float(d[3]); c=t.nodes.new('ShaderNodeTexImage'); c.image=img(d[5]); t.links.new(c.outputs[0],b.inputs['Base Color'])
    if 'cutout' in d[7]:
        ge=t.nodes.new('ShaderNodeNewGeometry'); mm=t.nodes.new('ShaderNodeMath'); mm.operation='GREATER_THAN'; mm.inputs[1].default_value=.35; t.links.new(c.outputs[1],mm.inputs[0])
        su=t.nodes.new('ShaderNodeMath'); su.operation='SUBTRACT'; su.use_clamp=True; t.links.new(mm.outputs[0],su.inputs[0]); su.inputs[1].default_value=0; t.links.new(su.outputs[0],b.inputs['Alpha'])
    if d[8]!='-':
        n=t.nodes.new('ShaderNodeTexImage'); n.image=img(d[8],True); k=t.nodes.new('ShaderNodeNormalMap'); t.links.new(n.outputs[0],k.inputs['Color']); t.links.new(k.outputs[0],b.inputs['Normal'])
def add(name,clip,fr,pos,rz):
    before=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=R+'/Models/npc_%s.fbx'%name)
    new=[x for x in bpy.data.objects if x not in before]; root=next(x for x in new if x.parent is None); arm=next(x for x in new if x.type=='ARMATURE')
    for x in new:
        if x.type=='MESH':
            dedupe(x)
            for s in x.material_slots: mat(s.material)
    bpy.context.view_layer.update()
    mk={k:next(x for x in new if x.name.startswith(k)).matrix_world.translation.copy() for k in('_mo','_mx','_my','_mz')}
    assert (mk['_my']-mk['_mo']-Vector((0,1,0))).length<1e-3, mk
    role,g,pz,rest=npc[name]; F,fing=clips[clip]; p,Q=F[fr%len(F)]
    H=Matrix.Translation(pos)@Matrix.Rotation(rz,4,'Z'); allq=dict(zip(BODY,Q)); allq.update(zip(FI,fing)); rq=dict(zip(BODY+FI,rest)); err=0
    for bn in BODY+FI:
        pb=arm.pose.bones[bn]; rw=(arm.matrix_world@pb.bone.matrix_local); r0=rw.to_quaternion(); err=max(err,r0.rotation_difference(rq[bn]).angle%(2*math.pi))
        delta=allq[bn]@rq[bn].inverted(); w=(delta@r0).to_matrix().to_4x4()
        bpy.context.view_layer.update(); loc=(arm.matrix_world@pb.matrix).translation.copy()
        if bn=='Bip01 Pelvis': loc=Vector((p[0],p[1],p[2]*pz))
        w.translation=loc; sc=arm.matrix_world.to_scale()[0]; pb.matrix=arm.matrix_world.inverted()@w@Matrix.Scale(sc,4)
    bpy.context.view_layer.update(); root.matrix_world=H@root.matrix_world
    print('ADD',name,clip,'rest err deg',round(min(err,2*math.pi-err)*57.3,2))
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=24; sc.cycles.use_denoising=True; sc.cycles.transparent_max_bounces=48
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.55,.65,.8,1); w.node_tree.nodes['Background'].inputs[1].default_value=.55
l=bpy.data.lights.new('s','SUN'); l.energy=3.2; l.angle=.05; lo=bpy.data.objects.new('s',l); lo.rotation_euler=(.85,0,2.5); sc.collection.objects.link(lo)
bpy.ops.mesh.primitive_plane_add(size=60); g=bpy.data.materials.new('g'); g.use_nodes=True; g.node_tree.nodes['Principled BSDF'].inputs[0].default_value=(.22,.22,.23,1); bpy.context.object.data.materials.append(g)
cd=bpy.data.cameras.new('c'); cam=bpy.data.objects.new('c',cd); sc.collection.objects.link(cam); sc.camera=cam
def look(p,t,f): cam.location=p; cam.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler(); cd.lens=f
if mode=='all':
    ns=list(npc)
    for i,n in enumerate(ns):
        gg=npc[n][1]; c=['walk','idle','run'][i%3]; c='hero_walk' if n=='hero' else gg+'_'+c
        add(n,c,5+i*3,((4.5-i%10)*0.95,-(i//10)*1.9+1,0 if i<10 else 0),0.0)
    look((0,11.5,2.3),(0,0,.95),42); sc.render.resolution_x,sc.render.resolution_y=1800,640
else:
    for i,n in enumerate(mode.split(',')): add(n,npc[n][1]+'_idle',10,((len(mode.split(','))-1)/2*.55-i*.55,0,0),0)
    look((0,3.0,1.55),(0,0,1.4),50); sc.render.resolution_x,sc.render.resolution_y=1800,1000; sc.cycles.samples=40
sc.render.filepath=out; bpy.ops.render.render(write_still=True)
