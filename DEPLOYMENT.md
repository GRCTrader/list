# Deployment Guide - Wine Inventory System

## 🚀 Quick Deploy to Render.com (Recommended - FREE)

Render.com is the easiest way to deploy this Flask app. It's free and takes about 5 minutes.

### Step 1: Prepare Your Code
1. Make sure your code is in a Git repository (GitHub, GitLab, or Bitbucket)
2. If you don't have a repo yet:
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git remote add origin YOUR_GITHUB_REPO_URL
   git push -u origin main
   ```

### Step 2: Deploy on Render
1. **Sign up at [render.com](https://render.com)** (free account)
2. **Click "New +" → "Web Service"**
3. **Connect your GitHub/GitLab repository**
4. **Configure the service:**
   - **Name**: `wine-inventory` (or any name you like)
   - **Region**: Choose closest to you
   - **Branch**: `main` (or your default branch)
   - **Root Directory**: Leave empty (or `.` if needed)
   - **Environment**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `python app.py`
   - **Plan**: Select **Free** plan

5. **Add Environment Variables** (click "Advanced"):
   - `ADMIN_USERNAME` = `king`
   - `ADMIN_PASSWORD` = `1931`
   - `SECRET_KEY` = (click "Generate" to auto-generate)
   - `PORT` = `10000` (Render sets this automatically, but include it)

6. **Click "Create Web Service"**
7. **Wait 5-10 minutes** for deployment
8. **Your app will be live at**: `https://wine-inventory.onrender.com` (or your custom URL)

### Step 3: Upload Your CSV File
After deployment:
1. Go to your Render dashboard
2. Click on your service
3. Go to "Shell" tab
4. Upload your CSV file:
   ```bash
   # Use the file upload in Render dashboard, or:
   # Put the CSV file in your Git repo so it gets deployed automatically
   ```

**Recommended**: Add the CSV file to your Git repository so it's included in deployment.

### Step 4: Access Your App
- Visit your Render URL
- Log in with: **Username**: `king`, **Password**: `1931`
- The system will auto-import the CSV on first startup

---

## 📋 Alternative: Railway.app (Also FREE)

1. **Sign up at [railway.app](https://railway.app)**
2. **Click "New Project" → "Deploy from GitHub repo"**
3. **Select your repository**
4. **Add Environment Variables**:
   - `ADMIN_USERNAME` = `king`
   - `ADMIN_PASSWORD` = `1931`
   - `SECRET_KEY` = (generate a random string)
5. **Railway auto-detects Python and deploys!**

---

## ⚠️ Important Notes

### Database Storage
- **SQLite files are ephemeral** on free hosting - they reset when the app restarts
- **For production**, consider:
  1. **Upgrade to Render paid plan** (starts at $7/month) for persistent disk
  2. **Use PostgreSQL** (free tier available on Render/Railway)
  3. **Backup your database regularly** by exporting CSV

### CSV File Location
- Put your CSV file in the Git repository so it deploys with the app
- Or upload it via the web interface after first deployment

### Security
- **Change the secret key** in production (use a long random string)
- Consider changing admin password for production use
- Use environment variables for all secrets (already configured)

---

## 🔧 Local Development Setup

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the app
python app.py

# Access at http://localhost:5001
```

---

## 📦 What Gets Deployed

- `app.py` - Main Flask application
- `templates/index.html` - Frontend interface
- `requirements.txt` - Python dependencies
- `Wine by location October 2025 - EH.csv` - Your wine data (include in repo)
- `render.yaml` - Render configuration (optional)
- `runtime.txt` - Python version (optional)

---

## 🆘 Troubleshooting

**Deployment fails:**
- Check build logs in Render dashboard
- Ensure `requirements.txt` is correct
- Verify Python version (3.11 recommended)

**App won't start:**
- Check start command: `python app.py`
- Verify PORT environment variable is set
- Check logs for database errors

**Can't log in:**
- Verify environment variables are set correctly
- Check that ADMIN_USERNAME and ADMIN_PASSWORD match

**Database resets:**
- This is expected on free tier (ephemeral storage)
- Export CSV regularly as backup
- Consider upgrading to paid plan for persistence

---

## 💡 Tips

1. **Use Git** to version control your code and CSV updates
2. **Regular backups**: Export CSV weekly/monthly
3. **Monitor usage**: Free tier has limits
4. **Custom domain**: Render supports custom domains (paid feature)

