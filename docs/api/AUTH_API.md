# Authentication API

## Endpoints

### POST /v1/auth/register
Register a new user.

**Request**:
```json
{
  "email": "user@example.com",
  "password": "secure_password"
}
```

**Response** (201):
```json
{
  "user_id": "user",
  "email": "user@example.com",
  "message": "User registered successfully"
}
```

**Error** (400):
```json
{
  "detail": "Email already registered"
}
```

---

### POST /v1/auth/login
Login and get JWT token.

**Request** (form-data):
```
username: user@example.com
password: secure_password
```

**Response** (200):
```json
{
  "access_token": "eyJhbGci...",
  "token_type": "bearer",
  "expires_in": 86400
}
```

**Error** (401):
```json
{
  "detail": "Incorrect email or password"
}
```

---

### GET /v1/auth/me
Get current user info (requires authentication).

**Headers**:
```
Authorization: Bearer <token>
```

**Response** (200):
```json
{
  "user_id": "user",
  "email": "user@example.com",
  "is_active": true
}
```

**Error** (401):
```json
{
  "detail": "Could not validate credentials"
}
```

---

### POST /v1/auth/logout
Logout endpoint (stateless JWT, client-side only).

**Response** (200):
```json
{
  "message": "Logged out successfully. Please delete your token."
}
```

---

## Usage Example

### 1. Register
```bash
curl -X POST http://localhost:8000/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "test123"
  }'
```

**Response**:
```json
{
  "user_id": "user",
  "email": "user@example.com",
  "message": "User registered successfully"
}
```

---

### 2. Login
```bash
TOKEN=$(curl -X POST http://localhost:8000/v1/auth/login \
  -d "username=user@example.com&password=test123" \
  | jq -r '.access_token')

echo "Token: $TOKEN"
```

**Response**:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 86400
}
```

---

### 3. Use Token
```bash
curl http://localhost:8000/v1/auth/me \
  -H "Authorization: Bearer $TOKEN"
```

**Response**:
```json
{
  "user_id": "user",
  "email": "user@example.com",
  "is_active": true
}
```

---

### 4. Test Invalid Token
```bash
curl http://localhost:8000/v1/auth/me \
  -H "Authorization: Bearer invalid_token"
```

**Response** (401):
```json
{
  "detail": "Could not validate credentials"
}
```

---

## Authentication Flow

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Auth

    Client->>API: POST /v1/auth/register
    API->>Auth: hash_password()
    Auth-->>API: hashed_password
    API-->>Client: 201 Created

    Client->>API: POST /v1/auth/login
    API->>Auth: verify_password()
    Auth->>Auth: create_access_token()
    Auth-->>API: JWT token
    API-->>Client: 200 OK + token

    Client->>API: GET /v1/auth/me + Bearer token
    API->>Auth: verify_token()
    Auth->>Auth: get_current_user()
    Auth-->>API: User object
    API-->>Client: 200 OK + user info
```

---

## Security

### Password Hashing
- **Algorithm**: bcrypt
- **Rounds**: 12 (default)
- **Library**: passlib 1.7.4 + bcrypt 4.1.2

### JWT Tokens
- **Algorithm**: HS256
- **Secret**: `CHANGE_ME_IN_PRODUCTION` ⚠️
- **Expiration**: 24 hours (86400 seconds)
- **Claims**: 
  - `sub`: user_id
  - `exp`: expiration timestamp
  - `iat`: issued at timestamp

### Token Storage
- **Type**: Stateless
- **Location**: Client-side only
- **Revocation**: Not supported (stateless design)

---

## Default User

For testing purposes, a default admin user is available:

```
Email: admin@aifactory.com
Password: admin123
```

⚠️ **Change this in production!**

---

## Error Codes

| Code | Description |
|------|-------------|
| 200  | Success |
| 201  | Created (register) |
| 400  | Bad Request (email already registered) |
| 401  | Unauthorized (invalid credentials or token) |
| 422  | Validation Error (invalid email format, missing fields) |
| 500  | Internal Server Error |

---

## Rate Limiting

Currently, there is **no rate limiting** implemented on auth endpoints.

⚠️ **TODO**: Implement rate limiting in Kong (Fase 5) to prevent:
- Brute force attacks on `/login`
- Registration spam on `/register`

**Recommended limits**:
- `/login`: 5 attempts per minute per IP
- `/register`: 3 registrations per hour per IP

---

## Testing

### Unit Tests
See `tests/test_auth.py` for complete test suite.

```bash
# Run tests
docker exec ia-factory-rest-api pytest tests/test_auth.py -v
```

### Manual Testing
See "Usage Example" section above.

### Swagger UI
Interactive API documentation available at:
```
http://localhost:8000/docs
```

---

## Production Checklist

Before deploying to production:

- [ ] Change `SECRET_KEY` in environment variables
- [ ] Use strong SECRET_KEY (min 32 random bytes)
- [ ] Enable HTTPS only
- [ ] Implement rate limiting (Kong)
- [ ] Add password complexity requirements
- [ ] Implement account lockout after N failed attempts
- [ ] Add email verification for new registrations
- [ ] Implement password reset flow
- [ ] Store users in PostgreSQL (currently in-memory)
- [ ] Add audit logging for auth events
- [ ] Configure token expiration based on security needs
- [ ] Implement refresh tokens for long-lived sessions

---

## Future Enhancements

- [ ] OAuth2 integration (Google, GitHub)
- [ ] Two-factor authentication (2FA)
- [ ] Role-based access control (RBAC)
- [ ] User profile management
- [ ] Password change endpoint
- [ ] Email verification
- [ ] Password reset via email
- [ ] Session management in Redis
- [ ] Token blacklisting for logout
- [ ] Audit log of authentication events

---

## References

- **FastAPI Security**: https://fastapi.tiangolo.com/tutorial/security/
- **python-jose**: https://python-jose.readthedocs.io/
- **passlib**: https://passlib.readthedocs.io/
- **JWT.io**: https://jwt.io/

---

## Support

For issues or questions:
- Check Swagger UI: http://localhost:8000/docs
- Review tests: `tests/test_auth.py`
- See implementation: `services/core/shared/auth.py`

