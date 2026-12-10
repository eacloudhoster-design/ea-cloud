/** Fixed public copy; never display upstream diagnostics or credentials. */
export const provisioningMessages={
 PROVISIONING_CAPACITY_UNAVAILABLE:'Account setup is waiting for available server resources. Existing accounts remain connected.',
 PROVISIONING_SETUP_UNAVAILABLE:'Account setup could not start. Please try again; if it repeats, contact support.',
 PROVISIONING_NOT_STARTED:'Your earlier account setup did not start. Re-enter your MT5 details to connect securely.',
 BROKER_AUTHENTICATION_FAILED:'Check your account number, password and exact broker server, then try again.',
 BROKER_SERVER_UNAVAILABLE:'The broker server is unavailable. Check the exact server name or try again later.',
 ACCOUNT_ALREADY_BOUND:'This MT5 account is already linked to another profile. Use a separate follower account for copy trading.',
 OWNERSHIP_VERIFICATION_REQUIRED:'We could not confirm your authorization for this account. Please contact support.',
 PROVISIONING_OUTCOME_UNCERTAIN:'We’re checking whether the earlier connection attempt left a terminal assigned. Check the connection status before trying again. Contact support if it stays on hold.',
 REQUEST_EXPIRED:'Your connection request expired before it completed. Re-enter your MT5 details to try again.'
};
export function provisioningMessage(code){return typeof code==='string'&&Object.hasOwn(provisioningMessages,code)?provisioningMessages[code]:null;}
