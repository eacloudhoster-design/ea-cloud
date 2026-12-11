/** Retain only display values during a same-owner/account refresh failure. */
export function retainAccountReadings(previous:any,next:any,sameSession:boolean){
 if(!sameSession||!previous?.account?.login||!next?.account?.login||String(previous.account.login)!==String(next.account.login)||!previous.account.server||previous.account.server!==next.account.server||!next.connection)return next;
 const readings:Record<string,unknown>={};
 for(const key of ['balance','equity','profit','currency','leverage'])if(Object.hasOwn(previous.connection??{},key)&&!Object.hasOwn(next.connection,key))readings[key]=previous.connection[key];
 return {...next,connection:{...readings,...next.connection}};
}
