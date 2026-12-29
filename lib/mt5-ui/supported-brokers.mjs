/** Broker profiles available for new MT5 connections and provisioning. */
export const supportedMt5Brokers = [
  { id: "justmarkets", name: "JustMarkets" },
  { id: "exness", name: "Exness" },
  { id: "deriv", name: "Deriv" },
  { id: "xm", name: "XM Global" },
  { id: "rcg", name: "RCG Markets" },
  { id: "puprime", name: "PU Prime" },
];

export const supportedMt5BrokerIds = supportedMt5Brokers.map(({ id }) => id);

export function isSupportedMt5Broker(value) {
  return typeof value === "string" && supportedMt5BrokerIds.includes(value);
}

export const reviewBrokers = [...supportedMt5Brokers];
