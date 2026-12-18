import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {randomUUID} from 'node:crypto';
const dir=mkdtempSync(join(tmpdir(),'lc0001-'));
process.env.MFR_PRIVATE_DIR=dir;
process.on('exit',()=>rmSync(dir,{recursive:true,force:true}));
const {LocalAdapter,operations}=await import('./adapter.mjs');
const peer='0x0000000000000001';
function fixture(){
  let active=true;
  const sent=[],events=[];
  const a=new LocalAdapter(peer,{live:p=>active&&p===peer,
    submit:async(id,b)=>{sent.push([id,b.length]);return true},
    event:(t,v)=>events.push([t,v])});
  const request=(operation,parameters={})=>{
    const operation_id=randomUUID().replaceAll('-','');
    return [JSON.stringify({operation,parameters,operation_id,target:a.target,
       version:1,expires_at:Date.now()+9000}),operation_id];
  };
  return {a,sent,events,request,disconnect:()=>active=false};
}
test('target, freshness, duplicate requests, APS acknowledgement and volume echo',async()=>{
 const {a,sent,events,request,disconnect}=fixture();
 const req=request('volume.set',{level:2});
 await assert.rejects(a.execute(req[0],'wrong'));
 await assert.rejects(a.execute(...request('volume.set',{level:4})));
 await assert.rejects(a.execute(req[0].replace(peer,'0x0000000000000002'),req[1]));
 assert.equal(sent.length,0);
 await a.execute(...req);assert.deepEqual(sent,[[1,9]]);
 assert.ok(a.confirm(1,'confirmed'));assert.ok(!a.confirm(1,'confirmed'));
 a.receive(Buffer.from('010500051304000102','hex'));
 assert.ok(events.some(([,e])=>e.event==='volume_report' && e.volume===2));
 await assert.rejects(a.execute(...req));
 disconnect();await assert.rejects(a.execute(...request('clock.sync',{time_zone:'America/Sao_Paulo'})));
 a.stop();
});
test('local authorization inspection does not transmit',async()=>{
 const {a,request,sent}=fixture();
 await a.execute(...request('authorization.inspect'));
 assert.equal(sent.length,0);
 assert.ok(operations.includes('credential.reveal'));
});
test('validate clock and report only delivery',async()=>{
 const {a,request,sent}=fixture();
 await a.execute(...request('clock.sync',{time_zone:'America/Sao_Paulo'}));
 assert.deepEqual(sent,[[1,12]]);
 assert.ok(a.confirm(1,'confirmed'));
});
test('managed authorization requires acceptance and protected response',async()=>{
 const {a,sent,request,events}=fixture();
 await assert.rejects(a.execute(...request('remote.unlock')));
 await a.execute(...request('authorization.register',{confirm:'OWNER_APPROVED_REPLACE_REMOTE_AUTHORIZATION'}));
 assert.deepEqual(sent,[[1,29]]);
 a.confirm(1,'confirmed');
 a.receive(Buffer.from('0305000730000003000001','hex'));
 assert.ok(events.some(([,e])=>e.event?.includes('confirmed')));
 a.stop();
});
test('scheduled credential passes through the extended transport',async t=>{
 const {a,sent,request}=fixture();
 t.mock.timers.enable({apis:['Date'],now:Date.now()});
 await a.execute(...request('clock.sync',{time_zone:'America/Sao_Paulo'}));
 a.confirm(1,'confirmed');
 t.mock.timers.tick(46000);a.poll();
 const start=Math.floor(Date.now()/1000)+120;
 await a.execute(...request('temporal.create',{generation:0,kind:'temporary',confirm:'OWNER_VERIFIED_UNUSED_TEMPORAL_IDENTITY',
  profile:{category:32,reference:3,start,end:start+600,days:127,from:60,to:120}}));
 assert.deepEqual(sent,[[1,12],[2,35]]);
 a.stop();
});
