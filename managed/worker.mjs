// Private parent/child pipes only. stdout includes sensitive radio frames.
import {createInterface} from 'node:readline';
import {randomUUID} from 'node:crypto';
import {revealLabel} from './vendor/pin-reveal.mjs';
import {LocalAdapter,operations} from './adapter.mjs';
if(process.stdin.isTTY || process.stdout.isTTY)process.exit(2);
let reveal,adapter,pending,liveUntil=0,busy=false;
const emit=obj=>process.stdout.write(JSON.stringify(obj)+'\n');
const fields=new Set(('registration_operation_id control_operation_id physical_confirmed source method group_ref slot_ref operation operation_id stage submission delivery reason event status state generation group_id slot kind progress action outcome observed_at application_confirmed volume expires_at registered valid_until active remaining reset_id old_generation new_generation creation_id previous_operation_id reference_id credential_id expected_operation_id category reference start end days from to profile result evidence authorization version ciphertext').split(' '));
function safe(v){
 if(Array.isArray(v))return v.map(safe);
 if(!v||typeof v!=='object')return v;
 return Object.fromEntries(Object.entries(v).filter(([k])=>fields.has(k)).map(([k,x])=>[k,safe(x)]));
}
function settle(ok){
 const p=pending;
 if(!p)return;
 clearTimeout(p.timer);pending=null;p.resolve(ok);
}
function submit(id,data){
 if(pending)return false;
 return new Promise(resolve=>{
  pending={id,resolve,timer:setTimeout(()=>settle(false),1800)};
  emit({type:'send',id,body:data.toString('hex'),until:Date.now()+1000});
 });
}
async function onMessage(m){
 if(m.type==='init'&&!adapter){
  adapter=new LocalAdapter(m.peer,{live:p=>adapter.target.ieee_addr===p&&Date.now()<liveUntil,
   submit,event:(topic,value)=>{
    const result=safe(value);
    if(topic==='pin_sealed_v1'){
     if(!reveal || value.operation_id!==reveal.operation_id)return;
     result.oaep_label=revealLabel(reveal).toString('base64');
    }
    emit({type:'event',topic,value:result});
   }});
  emit({type:'ready',operations});return;
 }
 if(m.type==='pulse')liveUntil=Date.now()+11000;
 if(m.type==='queued'&&pending?.id===m.id)settle(m.ok===true);
 if(m.type==='ack')adapter.confirm(m.id,'confirmed');
 if(m.type==='rx')adapter.receive(Buffer.from(m.data,'hex'));
 if(m.type==='request'){
  if(busy || Date.now()>=m.until || m.until>Date.now()+2000)throw Error();
  busy=true;
  try{
   const operation_id=randomUUID().replaceAll('-','');
   const value=JSON.stringify({version:1,operation_id,target:adapter.target,
    operation:m.operation,parameters:m.parameters,expires_at:Date.now()+9000});
   if(m.operation==="credential.reveal")reveal=JSON.parse(value);
   await adapter.execute(value,operation_id);
  }finally{busy=false;reveal=null}
 }
}
const input=createInterface({input:process.stdin});
input.on('line',s=>{try{onMessage(JSON.parse(s)).catch(()=>emit({type:'rejected'}))}
 catch{process.exit(2)}});
setInterval(()=>adapter?.poll(),300).unref();
input.on('close',()=>{settle(false);adapter?.stop();process.exit(0)});
