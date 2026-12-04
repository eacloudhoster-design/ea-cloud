/** Existing enrolled accounts still require an exact original-owner gateway proof. */
export function legacyScannerOwnershipProof(proof:any,owner:number,login:string,server:string):boolean {
 return proof?.success===true&&proof.connected===true&&proof.simulation===false&&proof.login===Number(login)&&proof.server===server&&proof.role==='client'&&proof.owner_kind==='client'&&proof.owner_id===owner;
}
