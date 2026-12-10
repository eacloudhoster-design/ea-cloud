export const TRADE_COMMENT_SUFFIX = ' | EA Cloud';
function fitTradeComment(botName: string, maxBytes: number, suffix: string): string {
  if (typeof botName !== 'string' || !botName.trim()) throw Error('MENTOR_BOT_NAME_REQUIRED');
  let name = botName.trim();
  if (/[\x00-\x1f\x7f|]/u.test(name)) throw Error('MENTOR_BOT_NAME_INVALID');
  if (!Number.isSafeInteger(maxBytes) || maxBytes <= suffix.length) throw Error('BROKER_COMMENT_LIMIT_INVALID');
  let points = Array.from(name);
  while (Buffer.byteLength(points.join('') + suffix, 'utf8') > maxBytes) points.pop();
  name = points.join('').trimEnd();
  if (name.toLowerCase() === 'chart scanner') throw Error('MENTOR_BOT_NAME_INVALID');
  if (!name) throw Error('MENTOR_BOT_NAME_TOO_LONG_FOR_BROKER');
  return name + suffix;
}


export function formatTradeComment(botName: string, maxBytes = 29): string {
  return fitTradeComment(botName, maxBytes, TRADE_COMMENT_SUFFIX);
}

export function matchesTradeComment(comment: unknown, botName: string): boolean {
  return comment === formatTradeComment(botName) || comment === fitTradeComment(botName, 29, '| EA Cloud');
}
