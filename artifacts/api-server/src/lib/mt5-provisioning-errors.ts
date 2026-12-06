/** Only authenticated private-driver evidence can establish no allocation occurred. */
export class ProvisioningNotStartedError extends Error {
 constructor(code:'PROVISIONING_CAPACITY_UNAVAILABLE'|'PROVISIONING_SETUP_UNAVAILABLE'|'ACCOUNT_ALREADY_BOUND'){super(code);this.name='ProvisioningNotStartedError';}
}
export function notStartedResponse(data:any,status:number,requestId:string):ProvisioningNotStartedError|null{
 if(!data||data.executionEnabled!==false||data.allocationStarted!==false)return null;
 if(data.requestId!==requestId)return null;
 if(status===503&&['PROVISIONING_CAPACITY_UNAVAILABLE','PROVISIONING_SETUP_UNAVAILABLE'].includes(data.code))return new ProvisioningNotStartedError(data.code);
 if(status===409&&data.code==='ACCOUNT_ALREADY_BOUND')return new ProvisioningNotStartedError('ACCOUNT_ALREADY_BOUND');
 return null;
}
