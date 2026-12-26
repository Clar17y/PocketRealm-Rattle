-- Read the value and the presence of an expiry in one Redis 7 EVAL_RO.
-- The key may legitimately have expired. A persistent key is a storage fault.
if #KEYS ~= 1 or #ARGV ~= 0 then
  return redis.error_reply("ERR wrong number of keys or arguments")
end

local value = redis.call("GET", KEYS[1])
if value and redis.call("PTTL", KEYS[1]) == -1 then
  return redis.error_reply("ERR counter missing expiry")
end
return value
