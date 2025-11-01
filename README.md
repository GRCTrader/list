# Wine Inventory Management System

A web-based wine inventory management system for restaurants. Track wine stock, get daily refill reports, and manage your inventory easily.

## 🚀 Quick Start (Local)

```bash
# Install dependencies
pip install -r requirements.txt

# Run the app
python app.py

# Open browser to http://localhost:5001
# Login: king / 1931
```

## 🌐 Deploy to Cloud (FREE)

**👉 See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed deployment instructions**

### Quick Deploy Options:

1. **Render.com** (Recommended - 5 min setup)
   - Sign up at render.com
   - Connect your GitHub repo
   - Click deploy
   - Add environment variables (see DEPLOYMENT.md)
   - Done! Your app is live

2. **Railway.app** (Alternative)
   - Sign up at railway.app
   - Deploy from GitHub
   - Add environment variables
   - Automatic deployment

## Features

- 📊 **Dashboard**: Quick overview with stats and low stock alerts
- 📋 **Inventory Management**: View all wines with search and filters
- 🔄 **Update Stock**: Simple +/- interface for recording transactions
- 📋 **Print Menu**: Generate professional wine menus (print-ready)
- 🚨 **Low Stock Alerts**: Automatic alerts for wines with 1-5 bottles
- 📥 **Empty Wines**: Review and delete wines with 0 stock
- 📈 **Daily Reports**: Track what changed each day
- 🔄 **Transaction History**: View complete history with rollback capability
- 📥 **CSV Import/Export**: Import initial data, auto-update master CSV

## Login Credentials

- **Username**: `king`
- **Password**: `1931`

(Change in production via environment variables)

## File Structure

```
Wine Somerrro/
├── app.py                 # Flask backend
├── templates/
│   └── index.html         # Frontend interface
├── requirements.txt       # Python dependencies
├── DEPLOYMENT.md          # Deployment guide
├── render.yaml            # Render.com config (optional)
└── Wine by location October 2025 - EH.csv  # Your wine data
```

## Requirements

- Python 3.11+
- Flask 3.0.0
- flask-cors 4.0.0

## Daily Workflow

1. **Update Stock**: Use "Update Stock" tab to record sales/additions (+10, -5, etc.)
2. **Check Dashboard**: See urgent items at a glance
3. **Generate Reports**: Get daily reports of what needs refilling
4. **Print Menu**: Generate updated menus for customers

## For Developers

- Backend: Flask (Python)
- Database: SQLite (can upgrade to PostgreSQL for production)
- Frontend: Vanilla JavaScript, HTML5, CSS3

## Support

For deployment help, see [DEPLOYMENT.md](DEPLOYMENT.md)
