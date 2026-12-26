if #KEYS ~= 1 or #ARGV ~= 1 then
  return redis.error_reply("ERR wrong number of keys or arguments")
end

local ttl_str = ARGV[1]
if not string.match(ttl_str, "^%d+$") then
  return redis.error_reply("ERR invalid TTL")
end
local ttl = tonumber(ttl_str)
if not ttl or ttl < 1 or ttl > 2147483647 then
  return redis.error_reply("ERR invalid TTL")
end

local key = KEYS[1]
-- GET fails before any mutation on a key of the wrong type.
local raw = redis.call("GET", key)
if not raw then
  -- A Lua error does not roll back earlier commands. Write both fields at once.
  redis.call("SET", key, "1", "EX", ttl)
  return 1
end

-- Keep the result representable by the Rattle account window.
if not string.match(raw, "^[1-9]%d*$") or tonumber(raw) >= 4294967295 then
  return redis.error_reply("ERR corrupt counter value")
end

if redis.call("TTL", key) == -1 then
  return redis.error_reply("ERR counter missing expiry")
end

return redis.call("INCR", key)
