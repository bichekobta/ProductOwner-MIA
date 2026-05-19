-- Kong pre-function plugin to validate JWT and inject user headers
-- This runs BEFORE routing to backend services

local http = require "resty.http"
local cjson = require "cjson.safe"

-- Get Authorization header
local auth_header = kong.request.get_header("Authorization")

-- Skip validation for public endpoints
local path = kong.request.get_path()
local is_public = string.match(path, "^/api/v1/auth/login") or
                  string.match(path, "^/api/v1/auth/register") or  
                  string.match(path, "^/healthz")

if is_public then
  return  -- Allow public endpoints without auth
end

-- Check Authorization header
if not auth_header then
  return kong.response.exit(401, { message = "Authorization required" })
end

-- Extract token
local token = string.match(auth_header, "Bearer%s+(.+)")
if not token then
  return kong.response.exit(401, { message = "Invalid Authorization format" })
end

-- Validate token via REST API /me endpoint
local httpc = http.new()
httpc:set_timeouts(2000, 2000, 2000)  -- 2s timeout

local res, err = httpc:request_uri("http://rest-api:8000/api/v1/auth/me", {
  method = "GET",
  headers = {
    ["Authorization"] = "Bearer " .. token,
  },
})

if not res then
  kong.log.err("Auth service error: ", err)
  return kong.response.exit(503, { message = "Auth service unavailable" })
end

if res.status ~= 200 then
  return kong.response.exit(401, { message = "Invalid or expired token" })
end

-- Parse user info
local user_info, decode_err = cjson.decode(res.body)
if not user_info then
  kong.log.err("Failed to decode user info: ", decode_err)
  return kong.response.exit(500, { message = "Auth response invalid" })
end

-- Inject user info headers for downstream services
kong.service.request.set_header("X-User-Id", user_info.user_id)
kong.service.request.set_header("X-User-Email", user_info.email)
kong.service.request.set_header("X-User-Username", user_info.username)

kong.log.info("Authenticated user: ", user_info.user_id)

