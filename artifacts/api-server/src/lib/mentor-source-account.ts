import {db,pool,mt5ConnectionsTable} from '@workspace/db';
import {and,desc,eq} from 'drizzle-orm';
/** Existing inventory/audit records provide source selection without narrowing MT5 logins to int32. */
export async function selectedMentorAccount(mentorId:number){
 const [legacy]=await db.select().from(mt5ConnectionsTable).where(and(eq(mt5ConnectionsTable.mentorId,mentorId),eq(mt5ConnectionsTable.status,'connected'))).orderBy(desc(mt5ConnectionsTable.connectedAt)).limit(1);
 let selected:any;
 if(process.env.MT5_ACCOUNT_INVENTORY==='1')selected=(await pool.query("SELECT i.*,a.observed_at selected_at FROM mt5_account_inventory i JOIN mt5_account_inventory_audit a ON a.account_id=i.id AND a.event='selected' WHERE i.owner_kind='mentor' AND i.owner_id=$1 ORDER BY a.observed_at DESC,a.id DESC LIMIT 1",[mentorId])).rows[0];
 if(selected&&(!legacy||new Date(selected.selected_at).getTime()>=new Date(legacy.connectedAt).getTime()))return selected.state!=='linked'?null:{id:selected.id,login:Number(selected.login),server:selected.server,encryptedPassword:selected.encrypted_password,broker:selected.broker,accountMode:selected.account_mode};
 return legacy?{id:legacy.id,login:legacy.mt5Login,server:legacy.mt5Server,encryptedPassword:legacy.encryptedMt5Password,broker:null,accountMode:null}:null;
}
