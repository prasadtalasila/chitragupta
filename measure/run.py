import os,sys,zlib,subprocess,shutil,tarfile,io,gzip,glob,json
R=sys.argv[1];W=sys.argv[2]
OP=W+"/opt/v/bin/python";GS=W+"/opt/npm/node_modules/gifsicle/vendor/gifsicle";SV=W+"/opt/npm/node_modules/.bin/svgo"
work=W+"/meas/work";shutil.rmtree(work,ignore_errors=True);os.makedirs(work)
def z(b):return len(zlib.compress(b,6))
def files(ext):return sorted(p for p in glob.glob(R+"/docs/**/*",recursive=True) if p.endswith(ext))
out={}
# PNG lossless
import oxipng
b=a=0;n=0
for p in files(".png"):
    d=open(p,'rb').read();o=oxipng.optimize_from_memory(d,level=4);b+=len(d);a+=len(o);n+=1
out['png_lossless']=(n,b,a)
# GIF
g=R+"/docs/images/demo.gif";gb=os.path.getsize(g)
subprocess.run([GS,"-O3","-o",work+"/g1.gif",g],check=True,capture_output=True)
subprocess.run([GS,"-O3","--lossy=60","-o",work+"/g2.gif",g],check=True,capture_output=True)
out['gif']=(gb,os.path.getsize(work+"/g1.gif"),os.path.getsize(work+"/g2.gif"))
# SVG
cfg=work+"/svgo.config.mjs"
open(cfg,"w").write("export default {plugins:[{name:'preset-default',params:{overrides:{removeViewBox:false,cleanupIds:false}}}]};")
def svg(group):
    d=work+"/svg_"+group;os.makedirs(d,exist_ok=True);b=bc=a=ac=0;n=0
    for p in group_files[group]:
        o=d+"/"+str(n)+".svg";r=subprocess.run([SV,"--config",cfg,"-q","-i",p,"-o",o],capture_output=True)
        data=open(p,'rb').read();opt=open(o,'rb').read() if r.returncode==0 and os.path.exists(o) else data
        b+=len(data);bc+=z(data);a+=len(opt);ac+=z(opt);n+=1
    return (n,b,bc,a,ac)
allsvg=files(".svg")
group_files={'diagrams':[p for p in allsvg if '/docs/diagrams/' in p],'other':[p for p in allsvg if '/docs/diagrams/' not in p and not p.endswith('demo.svg')],'demo':[p for p in allsvg if p.endswith('demo.svg')]}
out['svg']={k:svg(k) for k in group_files}
# sdist composition
t=tarfile.open(W+"/whl/dl/sdist.tar.gz");keep=io.BytesIO();docs=0;docsraw=0;allraw=0
with tarfile.open(fileobj=keep,mode="w:gz") as o:
    for m in t.getmembers():
        allraw+=m.size
        if '/docs/' in m.name.split('chitragupta_cli-7.3.0',1)[1][:6] or m.name.split('/',2)[1:2]==['docs']:
            docsraw+=m.size;continue
        f=t.extractfile(m) if m.isfile() else None
        o.addfile(m,f)
out['sdist']=(os.path.getsize(W+"/whl/dl/sdist.tar.gz"),keep.tell(),allraw,docsraw)
json.dump(out,open(work+"/out.json","w"))
