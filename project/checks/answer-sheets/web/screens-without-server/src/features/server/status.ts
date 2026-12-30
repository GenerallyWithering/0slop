export const isServerUp = async () => (await fetch('/server/status')).ok
