* **Update**: [position from Wi-Fi](../positioning.md) (#12): without the
  server's network names nothing is sent (the connected-network fallback
  is gone); a failed page read keeps the last names, also from disk, and
  is retried after 10 to 120 seconds; the connected access point's
  `Strength` is converted from the station's scale (read in the
  NetworkManager source, to confirm on a real phone).
