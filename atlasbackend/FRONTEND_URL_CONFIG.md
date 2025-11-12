# Frontend URL Configuration - Automatic Domain Detection

## ✅ How It Works Now

The admin registration email login link is **automatically generated** from your `FRONTEND_URL` setting, just like referral links.

### Development
- **Default**: `http://localhost:5173`
- **Login Link**: `http://localhost:5173/admin/login`

### Production
- **Set in environment**: `FRONTEND_URL=https://yourdomain.com`
- **Login Link**: `https://yourdomain.com/admin/login`

## 🔧 Configuration

### Option 1: Environment Variable (Recommended for Production)
Set the `FRONTEND_URL` in your environment or `.env` file:

```bash
# .env file
FRONTEND_URL=https://yourdomain.com
```

### Option 2: Settings File
Edit `atlasbackend/settings.py`:

```python
FRONTEND_URL = env('FRONTEND_URL', default='https://yourdomain.com')
```

## 📧 Email Login Links

When you create a new admin, the email will automatically include:

**Development:**
```
Login Link: http://localhost:5173/admin/login
```

**Production (after setting FRONTEND_URL):**
```
Login Link: https://yourdomain.com/admin/login
```

## 🚀 Deployment Checklist

When deploying to production:

1. ✅ Set `FRONTEND_URL` environment variable to your production domain
2. ✅ No code changes needed
3. ✅ Email links will automatically use your production domain

### Example Production Setup

**On Heroku:**
```bash
heroku config:set FRONTEND_URL=https://atlas.yourdomain.com
```

**On AWS/DigitalOcean:**
Add to your environment variables:
```bash
export FRONTEND_URL=https://atlas.yourdomain.com
```

**In Docker:**
```yaml
environment:
  - FRONTEND_URL=https://atlas.yourdomain.com
```

## 🔄 How It Compares to Referral Links

Your referral system already works this way:
- ✅ Referral links use `FRONTEND_URL` automatically
- ✅ Admin login links now use `FRONTEND_URL` automatically
- ✅ Both adapt to your environment (dev/staging/production)

## 📝 Current Implementation

The code automatically reads from `settings.FRONTEND_URL`:

```python
# In admin_portal/views.py and admin_portal/admin.py
frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:5173')
login_url = f"{frontend_url}/admin/login"
```

This means:
- 🎯 No manual configuration needed
- 🎯 Works in development immediately
- 🎯 Automatically uses production domain when deployed
- 🎯 Same pattern as your existing referral system

## ✨ Benefits

1. **Zero Configuration in Development** - Works out of the box
2. **One Setting for Production** - Just set `FRONTEND_URL` once
3. **Consistent with Referral System** - Same pattern everywhere
4. **Environment-Aware** - Automatically adapts to dev/staging/prod
5. **No Hardcoded URLs** - Everything is dynamic

## 🧪 Testing

### Test in Development:
1. Create a new admin
2. Check the email - should have: `http://localhost:5173/admin/login`

### Test in Production:
1. Set `FRONTEND_URL=https://yourdomain.com`
2. Create a new admin
3. Check the email - should have: `https://yourdomain.com/admin/login`

That's it! No additional setup required. 🎉
