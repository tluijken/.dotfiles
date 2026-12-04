function FindProxyForURL(url, host) {
  if (host == "hs.baseflow.tech") return "DIRECT";
  if (dnsDomainIs(host, ".baseflow.tech")) return "SOCKS5 localhost:1055";
  return "DIRECT";
}
