export const supportedMt5Brokers: readonly Readonly<{ id: string; name: string }>[];
export const supportedMt5BrokerIds: readonly string[];
export function isSupportedMt5Broker(value: unknown): value is string;
export const reviewBrokers: typeof supportedMt5Brokers;
