EA Host Windows connector | Demo validation first

Use Windows 10/11 x64, desktop MT5 from your broker and Python 3.11+
from python.org with the Python launcher and Tcl/Tk. Extract all files.
Double-click Install.cmd as your normal Windows user. No inbound port
or scheduled service is needed. Only install from a trusted source.

1. Use a demo account on a PC the owner trusts. Check that no other EA,
   VPS or copier is managing that account. This tool cannot inspect other PCs.
2. The client selects Allow MT5 launch on the submitted account in the
   MetaTrader tab. It grants permission for one launch within five minutes.
   The owner may cancel before the connector redeems the link.
3. On that Windows PC open eahost.co.za/superadmin/app-access and choose
   Manual MT5 verification > Open in MT5. Accept the browser prompt within
   one minute. Verify the account and server in the Windows dialog.
4. On first use select the broker's official installed terminal64.exe.
   A copy of the signed executable is placed in its own account folder under
   %LOCALAPPDATA%\EA Host Connector\Terminals. It needs write access there.
   The connector does not import profiles, passwords, EAs or server lists.
5. MT5 can use a login already saved in this dedicated terminal. For first
   use the owner must sign in directly in trusted MT5 or use broker-authorized
   access. If the server is missing, add it via File > Open an Account.
   Never send passwords to support. The PC operator controls the terminal.
   Do not save credentials on an untrusted or shared computer.
6. Check that Algo Trading is off and compare the exact login and server
   with the portal. Use the portal's read-only check if needed. Only confirm
   verification after checking the session. The launcher does not verify
   a login, start a robot or grant trading permission.

Permission is consumed when the link is redeemed, even if local launch
is subsequently cancelled. Repeat the authorization if it expires, a
service restarts, or the link fails. Cancelling permission after redemption
does not terminate MT5 or revoke a saved broker login. Sign out in MT5 and
remove saved logins when access ends. A repeated launch for a running copy
is blocked. Keep the connector open until the terminal exits.

Uninstall.cmd removes the URL handler and launcher for this Windows user.
It retains terminal data. Never delete an active terminal or its data.
