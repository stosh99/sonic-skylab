# API Key Security Guide

## 🔐 Secure API Key Storage

### ✅ Best Practice: Use `.env` File (Environment Variables)

**Why this is secure:**
- ✅ API key never appears in your code
- ✅ Can be excluded from Git (won't be pushed to GitHub)
- ✅ Different keys for dev/test/production
- ✅ Easy to rotate keys without code changes

---

## 📋 Step-by-Step Setup

### Step 1: Create `.env` File

1. **Copy the template:**
   ```powershell
   # In your project directory
   cd c:\Users\shart\.gemini\antigravity\playground\sonic-skylab
   copy .env.template .env
   ```

2. **Edit `.env` file** with your actual API key:
   ```
   # Open .env in any text editor
   notepad .env
   ```

3. **Add your API key:**
   ```
   # OpenAI API Configuration (REQUIRED for hybrid approach)
   OPENAI_API_KEY=sk-proj-your-actual-key-here
   
   # Model Configuration
   PRIMARY_MODEL=gpt-4o          # For Quality Control Agent
   SECONDARY_MODEL=gpt-4o-mini   # For Product Line Specialists
   
   # Processing Configuration
   MAX_CONCURRENT_AGENTS=20
   BATCH_SIZE=20
   
   # Quality Thresholds
   QC_PASS_SCORE=70
   
   # Cost Controls
   MAX_BUDGET_PER_RUN=10.00
   
   # Logging
   LOG_LEVEL=INFO
   SAVE_INTERMEDIATE=true
   ```

4. **Save and close**

---

### Step 2: Verify `.gitignore` Exists

**CRITICAL:** Make sure `.env` is excluded from Git!

Check if `.gitignore` exists:
```powershell
ls .gitignore
```

**If it doesn't exist**, create it:
```powershell
notepad .gitignore
```

**Add this content:**
```
# Environment variables (NEVER commit!)
.env
.env.local
.env.*.local

# Database files
*.db
*.db-journal
*.sqlite
*.sqlite3

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
ENV/
build/
dist/
*.egg-info/

# IDE
.vscode/
.idea/
*.swp
*.swo

# Logs
logs/
*.log

# Cache
data/cache/
*.cache

# OS
.DS_Store
Thumbs.db

# Checkpoints (optional - remove if you want to commit them)
data/cache/checkpoints/*.json
```

---

### Step 3: Verify Security

**Test that `.env` is ignored:**
```powershell
git status
```

**Should NOT show `.env` in the list!**

If it does show up:
```powershell
# Add to gitignore
echo .env >> .gitignore

# Remove from git tracking (if already added)
git rm --cached .env
```

---

## 🔒 Security Best Practices

### ✅ DO:

1. **Use `.env` file for local development**
   ```python
   # Your code (already set up to use this)
   from dotenv import load_dotenv
   load_dotenv()
   
   api_key = os.getenv('OPENAI_API_KEY')  # ✅ Secure!
   ```

2. **Add `.env` to `.gitignore`**
   ```
   .env  # ✅ Never commits to Git
   ```

3. **Use different keys for dev/prod**
   ```
   .env            # Development key
   .env.production # Production key (different, limited permissions)
   ```

4. **Rotate keys regularly**
   - Change API key every 90 days
   - Immediately if compromised

5. **Use environment-specific keys**
   ```
   Development: sk-proj-dev-...
   Testing: sk-proj-test-...
   Production: sk-proj-prod-...
   ```

---

### ❌ DON'T:

1. **Never hardcode API keys in code**
   ```python
   # ❌ NEVER DO THIS!
   api_key = "sk-proj-abc123..."
   ```

2. **Never commit `.env` to Git**
   ```bash
   # ❌ BAD!
   git add .env
   git commit -m "added env"
   ```

3. **Never share API keys in messages/email**
   - Don't paste in Slack/Discord
   - Don't email API keys
   - Don't share screenshots with keys visible

4. **Never use production keys for development**
   - Use separate keys
   - Limit development key permissions

5. **Never log API keys**
   ```python
   # ❌ NEVER!
   logger.info(f"Using API key: {api_key}")
   ```

---

## 🛡️ Additional Security Measures

### 1. Set API Key Permissions (OpenAI Dashboard)

**Recommended restrictions:**
- ✅ Only allow specific models (GPT-4o, GPT-4o-mini)
- ✅ Set spending limits ($100/month)
- ✅ Restrict to specific IP addresses (if possible)
- ✅ Enable usage alerts

**How to set:**
1. Go to https://platform.openai.com/api-keys
2. Click your key
3. Set restrictions

---

### 2. Use Separate Keys for Different Purposes

```
OPENAI_EXTRACTION_KEY=sk-proj-extract-...  # Limited to GPT-4o-mini
OPENAI_QC_KEY=sk-proj-qc-...               # Limited to GPT-4o
OPENAI_ADMIN_KEY=sk-proj-admin-...         # Full access (use sparingly)
```

---

### 3. Monitor API Usage

**Set up alerts:**
```python
# In your code (optional)
if monitor.total_cost > 50:
    send_alert(f"API costs exceeded $50!")
```

**OpenAI Dashboard:**
- Set budget alerts
- Monitor daily usage
- Review API call logs

---

### 4. Key Rotation Strategy

**Every 90 days:**
1. Generate new API key in OpenAI dashboard
2. Update `.env` file
3. Test with new key
4. Deactivate old key
5. Document rotation in log

---

## 🔍 How to Check if API Key is Secure

### Security Checklist:

```powershell
# 1. Check .env exists
ls .env  # Should exist

# 2. Check .env is in .gitignore
cat .gitignore | Select-String ".env"  # Should show .env

# 3. Check .env is NOT in git
git status  # Should NOT show .env

# 4. Check .env is NOT in git history
git log --all --full-history -- .env  # Should be empty

# 5. Test loading env variables
python -c "from dotenv import load_dotenv; import os; load_dotenv(); print('✓ API key loaded' if os.getenv('OPENAI_API_KEY') else '✗ No key found')"
```

**All checks should pass!** ✅

---

## 📝 Quick Setup Script

**Copy and run this in PowerShell:**

```powershell
# Navigate to project
cd c:\Users\shart\.gemini\antigravity\playground\sonic-skylab

# Create .env from template
if (Test-Path .env.template) {
    Copy-Item .env.template .env
    Write-Host "✓ Created .env file" -ForegroundColor Green
} else {
    Write-Host "✗ .env.template not found" -ForegroundColor Red
}

# Check if .gitignore exists
if (Test-Path .gitignore) {
    # Check if .env is in .gitignore
    if (Select-String -Path .gitignore -Pattern "^\.env$" -Quiet) {
        Write-Host "✓ .env is in .gitignore" -ForegroundColor Green
    } else {
        # Add .env to .gitignore
        Add-Content -Path .gitignore -Value "`n.env"
        Write-Host "✓ Added .env to .gitignore" -ForegroundColor Green
    }
} else {
    # Create .gitignore with .env
    Set-Content -Path .gitignore -Value ".env"
    Write-Host "✓ Created .gitignore with .env" -ForegroundColor Green
}

# Open .env for editing
Write-Host "`n📝 Now edit .env and add your API key:" -ForegroundColor Yellow
Write-Host "   OPENAI_API_KEY=sk-proj-your-key-here`n" -ForegroundColor Cyan
notepad .env
```

---

## 🚨 If API Key is Compromised

**Immediate actions:**

1. **Revoke the key immediately**
   - Go to https://platform.openai.com/api-keys
   - Click "Revoke" on the compromised key

2. **Generate new key**
   - Create new API key
   - Update `.env` file

3. **Check for unauthorized usage**
   - Review usage logs
   - Check for unexpected charges
   - Contact OpenAI support if needed

4. **Prevent future compromise**
   - Review how it was compromised
   - Update security practices
   - Scan git history for leaked keys

---

## 📊 Production Deployment (Future)

When deploying to production server:

### Option 1: Environment Variables (Recommended)
```bash
# Set environment variable on server
export OPENAI_API_KEY=sk-proj-prod-key

# Your app reads from environment
import os
api_key = os.getenv('OPENAI_API_KEY')
```

### Option 2: Secret Management Service
```python
# AWS Secrets Manager
import boto3
secrets = boto3.client('secretsmanager')
secret = secrets.get_secret_value(SecretId='openai-api-key')

# Azure Key Vault
from azure.keyvault.secrets import SecretClient
client = SecretClient(vault_url=vault_url, credential=credential)
secret = client.get_secret('openai-api-key')
```

### Option 3: Docker Secrets
```yaml
# docker-compose.yml
services:
  app:
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    secrets:
      - openai_key
      
secrets:
  openai_key:
    external: true
```

---

## ✅ Summary

**Best Practice (What we're using):**
1. Store API key in `.env` file
2. Add `.env` to `.gitignore`
3. Load with `python-dotenv`
4. Never commit `.env` to Git
5. Use separate keys for dev/prod

**Your API key will be secure!** 🔒

---

## 🎯 Next Steps

1. ✅ Run the setup script above
2. ✅ Add your API key to `.env`
3. ✅ Verify `.env` is in `.gitignore`
4. ✅ Test that key loads correctly
5. ✅ Ready to run proof-of-concept!
