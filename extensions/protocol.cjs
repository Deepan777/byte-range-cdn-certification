'use strict';
// Loopback slice experiment. node extensions/protocol.cjs PATH_TO_NGINX NEW_OUTPUT_DIR
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),h2=require('node:http2'),cp=require('node:child_process'),os=require('node:os'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const bin=fs.realpathSync(process.argv[2]),out=path.resolve(process.argv[3]),base=path.resolve(__dirname,'../configs');
const digest=crypto.createHash('sha256').update(fs.readFileSync(bin)).digest('hex');
assert.equal(digest,JSON.parse(fs.readFileSync(path.join(base,'nginx.json'))).binary);
fs.mkdirSync(out);
for(const d of ['cache','logs','temp','conf'])fs.mkdirSync(path.join(out,d));
const host='127.0.0.1',K=65536,data=Buffer.alloc(8*K),profiles=[[0,0,0],[5,32,0],[20,8,5]];
for(let i=0;i<data.length;i++)data[i]=(i*31+(i>>>8)+(i>>>16))%251;
const locks=process.argv[4]==="locks";
let seed=locks?17122027:17122026,wire=[],child,uri,port,originPort;
function rnd(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
const origin=http.createServer((req,res)=>{
 const m=/^bytes=(\d+)-(\d+)$/.exec(req.headers.range||'');
 if(!m){res.writeHead(400);res.end();return}
 const a=+m[1],b=+m[2]+1,idx=+req.url.split('/')[1],[delay,rate,jitter]=profiles[idx];
 const ms=delay+(rate?1000*(b-a)/1048576/rate:0)+jitter*((a/K)%3)/2;
 wire.push({object:req.url,seq:req.headers['x-seq'],a,b,ms,conn:req.socket.remotePort,version:req.httpVersion});
 setTimeout(()=>{res.writeHead(206,{'Content-Range':'bytes '+a+'-'+(b-1)+'/'+data.length,'Content-Length':b-a,'Cache-Control':'public, max-age=3600'});res.end(data.subarray(a,b))},ms);
});
function listen(s){return new Promise(r=>s.listen(0,host,()=>r(s.address().port)))}
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const write=(f,obj)=>fs.appendFileSync(path.join(out,f),JSON.stringify(obj)+'\n');
async function trial(block,pos,[p,mode,protocol]){
 const lock=mode==="locked";
 const url='/'+p+(lock?'/locked/':'/')+block+'-'+pos,parallel=mode!=='serial',dupe=lock||mode==='overlap';
 const transport=protocol===2?h2.connect(uri):new http.Agent({keepAlive:true,maxSockets:parallel?4:1});
 const conns=new Set(),times=[],phases=[];
 function read(i,r){
  const start=performance.now(),a=dupe?0:i*2*K,b=a+2*K;
  const headers={range:'bytes='+a+'-'+(b-1),'x-seq':r+'-'+i};
  return new Promise((resolve,reject)=>{
   const consume=(stream,code,h,socket)=>{
    conns.add(socket.localPort);
    const chunks=[];
    stream.on('data',x=>chunks.push(x)).on('error',reject).on('end',()=>{
     try{
      assert.equal(code,206);assert.equal(h['content-range'],'bytes '+a+'-'+(b-1)+'/'+data.length);
      assert(Buffer.concat(chunks).equals(data.subarray(a,b)));
      times.push({i,r,ms:performance.now()-start,port:socket.localPort});resolve()
     }catch(e){reject(e)}
    })
   };
   if(protocol===2){
    const req=transport.request({':path':url,...headers});
    req.on('response',h=>consume(req,h[':status'],h,transport.socket)).on('error',reject);req.end()
   }else http.get(uri+url,{agent:transport,headers},res=>consume(res,res.statusCode,res.headers,res.socket)).on('error',reject)
  })
 }
 try{
  for(let r=0;r<2;r++){
   wire=[];
   const start=performance.now();
   if(parallel)await Promise.all([0,1,2,3].map(i=>read(i,r)));
   else for(let i=0;i<4;i++)await read(i,r);
   const elapsed=performance.now()-start;
   for(const w of wire)assert(w.object===url && w.a%K===0 && w.b-w.a===K && w.version==='1.1');
   phases.push({elapsed,wire})
  }
  write('raw.jsonl',{block,pos,p,mode,protocol,phases,times,connections:conns.size})
 } finally {transport.destroy()}
}
async function main(){
 originPort=await listen(origin);
 const tmp=http.createServer();port=await listen(tmp);await new Promise(r=>tmp.close(r));
 uri='http://'+host+':'+port;
 const conf=fs.readFileSync(path.join(base,'proxy.conf'),'utf8').replace('ORIGIN',originPort).replace('PROXY',port).replace('WIDTH',64).replace('server_name localhost;', 'server_name localhost;\n    http2 on;\n    proxy_cache_lock off;');
 const location=conf.slice(conf.indexOf('location / {'),conf.indexOf('    }',conf.indexOf('location / {'))+5);
 const extra=location.replace('location / {','location ~ ^/1/locked/ { proxy_cache_lock on;'); if(locks)assert(extra.includes('proxy_cache_lock on;'));
 fs.writeFileSync(path.join(out,'conf/nginx.conf'),locks?conf.replace(location,extra+'\n    '+location):conf);
 write('environment.jsonl',{date:new Date(),profiles,seed,locks,node:process.version,os:os.release(),cpu:os.cpus()[0].model,ram:os.totalmem(),digest,command:'node extensions/protocol.cjs <nginx.exe> <fresh-dir>'+ (locks?' locks':'')});
 child=cp.spawn(bin,[],{cwd:out,windowsHide:true,stdio:['ignore','ignore','pipe']});
 child.stderr.on('data',d=>fs.appendFileSync(path.join(out,'startup.log'),d));
 await pause(800);assert.equal(child.exitCode,null);
 for(let block=1;block<=9;block++){
  const arms=[];
  for(const p of (locks?[1]:[0,1,2]))for(const mode of locks?["locked","overlap"]:['serial','distinct','overlap'])for(const h of [1,2])arms.push([p,mode,h]);
  for(let j=arms.length-1;j>0;j--){let i=Math.floor(rnd()*(j+1));[arms[j],arms[i]]=[arms[i],arms[j]]}
  write('schedule.jsonl',{block,arms});
  for(let i=0;i<arms.length;i++)await trial(block,i,arms[i]);
  console.log('completed',block)
 }
}
main().catch(e=>{write('failures.jsonl',{error:e.message,wire});console.error(e);process.exitCode=1}).finally(()=>{
 if(child && child.exitCode===null)cp.spawnSync(bin,['-s','quit'],{cwd:out,windowsHide:true});
 origin.close();origin.closeAllConnections()
})
