#!/bin/bash
# cuttlefish-firewall.sh
# The host's own firewall for one phone. OCI's Ubuntu images refuse every
# incoming port but 22 and all forwarding. Run again at any time; a rule that is there stays single.
#
#   in:    1935 (the stream) from anywhere; the Control API only from CF_API_FROM
#   phone: the internet, but not private networks or the cloud's metadata address
#
# Settings:
#   CF_API_FROM  networks that may reach the Control API (default "10.0.0.0/8 172.16.0.0/12")
#   API_PORT     its port (default 8080)
#   IPTABLES     the command (default iptables)

set -euo pipefail

IPT="${IPTABLES:-iptables}"
API_PORT="${API_PORT:-8080}"

# Rules go in at the top, so the last one added is the first one read.
first() { "$IPT" -D "$@" 2>/dev/null || true; "$IPT" -I "$@"; }

for net in ${CF_API_FROM-10.0.0.0/8 172.16.0.0/12}; do
    first INPUT -p tcp --dport "$API_PORT" -s "$net" -j ACCEPT
done
first INPUT -p tcp --dport 1935 -j ACCEPT

first FORWARD -o cvd-+ -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
first FORWARD -i cvd-+ -j ACCEPT
for net in 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 169.254.0.0/16; do
    first FORWARD -i cvd-+ -d "$net" -j REJECT
done
