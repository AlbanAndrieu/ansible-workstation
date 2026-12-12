# Offline only: reduce known synthetic Suricata alerts to fixed counters.
# Usage: jq -n -e -f eve-summary.jq private-eve.json
# No payload, IP, URL, signature text, or sensor-supplied identity is emitted.
def record:
  if type != "object" then error("invalid EVE record")
  elif (.event_type | type) != "string" then error("missing EVE event type")
  elif .event_type == "alert" then
    if (.alert | type) != "object" then error("invalid EVE alert")
    elif (.alert.signature_id | type) != "number" then error("invalid EVE SID")
    elif .alert.signature_id != (.alert.signature_id | floor) then error("invalid EVE SID")
    else .alert end
  else null end;
reduce inputs as $event (
  {schemaVersion: 1, sensor: "suricata", scope: "synthetic-lab",
   verdict: "observed-only", records: 0, uriAlerts: 0, bodyAlerts: 0};
  if .records >= 100000 then error("EVE record limit exceeded") else . end
  | .records += 1
  | ($event | record) as $alert
  | if $alert == null then .
    elif ($alert.gid == 1 and $alert.rev == 1 and $alert.signature_id == 9900401) then .uriAlerts += 1
    elif ($alert.gid == 1 and $alert.rev == 1 and $alert.signature_id == 9900402) then .bodyAlerts += 1
    else . end
)
| if .records == 0 then error("empty EVE input") else . end
