import { db, usersTable } from '@workspace/db';
import { eq } from 'drizzle-orm';
import { resolveCurrentAppSessionAccess } from './app-session-access';

import {formatTradeComment} from './trade-comment-format';
export {formatTradeComment,TRADE_COMMENT_SUFFIX} from './trade-comment-format';

/** Resolve from the original current licence, never from a signal or UI label. */
export async function licensedMentorBot(clientId: number) {
  const access = await resolveCurrentAppSessionAccess(clientId);
  if ('code' in access) throw Error(access.code);
  const [mentor] = await db.select({name: usersTable.robotName, status: usersTable.status, role: usersTable.role})
    .from(usersTable).where(eq(usersTable.id, access.mentorId)).limit(1);
  if (!mentor || mentor.status !== 'approved' || !['mentor', 'superadmin'].includes(mentor.role)) throw Error('MENTOR_NOT_APPROVED');
  formatTradeComment(mentor.name ?? '');
  return {mentorId: access.mentorId, botName: mentor.name!.trim()};
}
