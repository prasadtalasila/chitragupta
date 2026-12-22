const pp=require('/usr/local/lib/node_modules/puppeteer-core'),http=require('http'),fs=require('fs'),path=require('path');
const S=JSON.parse(fs.readFileSync('/tmp/wf1528/scenes.json')),D='/tmp/wf1528/dist';let cur;
const T={'.js':'text/javascript','.css':'text/css','.html':'text/html'};
const srv=http.createServer((q,r)=>{if(q.url==='/scene.js'){r.setHeader('content-type','text/javascript');return r.end('window.SCENE='+JSON.stringify(cur))}
 const f=path.join(D,path.normalize(q.url));if(!fs.existsSync(f)){r.statusCode=404;return r.end()}r.setHeader('content-type',T[path.extname(f)]||'application/octet-stream');fs.createReadStream(f).pipe(r)});
srv.listen(0,'127.0.0.1',async()=>{const b=await pp.launch({executablePath:process.argv[2],headless:true,args:['--no-sandbox']});fs.mkdirSync('/tmp/wf1528/out',{recursive:true});
for(const [n,s] of Object.entries(S)){cur=s;const p=await b.newPage();p.on('pageerror',e=>console.log(n,'ERR',e.message));await p.setCacheEnabled(false);await p.setViewport({width:s.w,height:s.height,deviceScaleFactor:2});
await p.goto(`http://127.0.0.1:${srv.address().port}/wf.html`);await new Promise(r=>setTimeout(r,1200));
if(s.menu){await p.click('[data-cards-filters-toggle]');await new Promise(r=>setTimeout(r,500))}
await p.screenshot({path:`/tmp/wf1528/out/${n}.png`});await p.close()}
await b.close();srv.close()});
