// Local transport for the Apache-2.0 Intelbras MFR LC0001 operation contract.
// No broker or remote listener. Only an owner-approved interactive session
// may supply a fresh, scoped request. Radio identity comes from the parent.
import {AsyncLocalStorage} from 'node:async_hooks';
import {LC0001Operations} from './vendor/operations-lc0001.mjs';
import {OperationGateway,parseOperationRequest} from './vendor/operation-contract.mjs';
import {TransactionCoordinator} from './vendor/transaction-coordinator.mjs';
import {modelProfile,modelCapabilities} from './vendor/models.mjs';
import {protocolForProfile,codec} from './vendor/codec.mjs';

export const operations=modelCapabilities('LC0001').contract_v1;
const protocol=protocolForProfile(modelProfile('LC0001'));
export class LocalAdapter {
  constructor(peer, link) {
    if (!/^0x[0-9a-f]{16}$/.test(peer) || /^0x(0{16}|f{16})$/.test(peer)) throw Error('Invalid peer');
    const target=Object.freeze({ieee_addr:peer,model_id:'LC0001'});
    this.target=target;
    const ctx=new AsyncLocalStorage();
    const options=Object.freeze({mfr7000_volume_trial:true,mfr7000_clock_trial:true,
      mfr7000_managed_remote:true,mfr7000_managed_credentials:true,mfr7000_pin_reveal:true,
      mfr_time_zone:'America/Sao_Paulo'});
    let seq=0;
    const active=()=>link.live(peer);
    const transport={
      capabilities:{acknowledgedEp0:true}, nextTransactionId:()=>++seq,
      execute:async task=>task(),
      sendFrame:async frame=>{
        if (!active() || frame.destination!==0x1241 || frame.data.length>35 ||
            !ctx.getStore()?.owner || Date.now()>=ctx.getStore().expires) throw Error('Inactive link');
        protocol.validateOutbound(frame);
        const accepted=await link.submit(frame.transactionId,frame.data);
        return {accepted:accepted===true,detail:'local serial queue'};
      }
    };
    const ports={
      isLive:active,targetIeee:()=>peer,modelId:()=>target.model_id,
      acceptsSource:n=>n===0x1241&&active(),transport:()=>transport,
      codec:()=>codec,logger:{},zigbee:{resolveEntity:id=>id===peer?{options}:null},
      // Map the upstream freshness contract to a single local owner prompt.
      mqttContext:ctx,mqttGuardReady:()=>active() && ctx.getStore()?.owner===true,
      mqtt:{publish:async(topic,json)=>link.event(topic.split('/').at(-1),JSON.parse(json))},
      publishRx:()=>{},publishHaEvents:({events})=>events.forEach(e=>link.event('access',e)),
    };
    const tx=new TransactionCoordinator(ports);
    const service=new LC0001Operations({...ports,transactions:tx});
    const gateway=new OperationGateway({...ports,transactions:tx,activeOperations:()=>service});
    this.poll=()=>{if(active())service.poll()};
    this.stop=()=>{tx.reset();service.reset()};
    this.receive=data=>{
      if(active() && Buffer.isBuffer(data) && data.length>=4 && data.length<=96)
        service.onRx('esp32',0x1241,data);
    };
    this.confirm=(transactionId,outcome)=>{
      const ev={sourceEndpoint:0,transactionId,outcome};
      if(!tx.acceptConfirmation(ev))return false;
      service.onConfirm(ev);
      gateway.onDelivery(tx.snapshot().find(e=>e.transactionId===transactionId));
      return true;
    };
    this.execute=async (value,approval)=>{
      const req=parseOperationRequest(value);
      if (!active() || approval!==req.operation_id || req.target.ieee_addr!==peer ||
          req.target.model_id!=='LC0001') throw Error('Target or approval mismatch');
      return ctx.run({blocked:false,owner:true,expires:req.expires_at},
        ()=>gateway.execute({ieeeAddr:peer,networkAddress:0x1241,value}));
    };
  }
}
