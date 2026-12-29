// Only generate source for the same restricted identifiers accepted by the review API.
export function terminalCheck(login, server) {
  if (
    typeof login !== "string" ||
    !/^[1-9]\d{0,15}$/.test(login) ||
    !Number.isSafeInteger(Number(login)) ||
    typeof server !== "string" ||
    !/^[a-z0-9][a-z0-9 ._()-]{0,255}$/i.test(server)
  )
    return null;

  return `// EA Host: local check only. No account switching, network requests or orders.
void OnStart()
{
   if (!TerminalInfoInteger(TERMINAL_CONNECTED))
   {
      Alert("Disconnected. Sign in using File > Login to Trade Account first.");
      return;
   }
   if (AccountInfoInteger(ACCOUNT_LOGIN) != ${login} ||
       AccountInfoString(ACCOUNT_SERVER) != "${server}")
   {
      Alert("Account or server mismatch. Do not approve this request.");
      return;
   }
   Alert("Connected account matches #${login} on ${server}. Trading permissions and hosting are not verified.");
}
`;
}
