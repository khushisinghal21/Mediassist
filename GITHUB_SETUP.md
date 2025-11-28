# GitHub Repository Setup Guide

Follow these commands step by step to set up your GitHub repository for MediAssist.

## Step 1: Initialize Git Repository

```bash
cd /Users/khushisinghal/mediassist
git init
```

## Step 2: Add All Files to Git

```bash
git add .
```

## Step 3: Make Initial Commit

```bash
git commit -m "Initial commit: MediAssist - AI-powered healthcare companion"
```

## Step 4: Create GitHub Repository

**Option A: Using GitHub Web Interface (Recommended)**
1. Go to https://github.com/new
2. Repository name: `mediassist` (or your preferred name)
3. Description: "AI-powered healthcare companion for elderly users"
4. Choose Public or Private
5. **DO NOT** initialize with README, .gitignore, or license (we already have these)
6. Click "Create repository"

**Option B: Using GitHub CLI (if installed)**
```bash
gh repo create mediassist --public --description "AI-powered healthcare companion for elderly users"
```

## Step 5: Add Remote Repository

Replace `YOUR_USERNAME` with your GitHub username:

```bash
git remote add origin https://github.com/YOUR_USERNAME/mediassist.git
```

Or if using SSH:
```bash
git remote add origin git@github.com:YOUR_USERNAME/mediassist.git
```

## Step 6: Verify Remote

```bash
git remote -v
```

## Step 7: Push to GitHub

```bash
git branch -M main
git push -u origin main
```

## Step 8: Verify on GitHub

Visit `https://github.com/YOUR_USERNAME/mediassist` to see your repository.

---

## Additional Commands

### Check Status
```bash
git status
```

### View Commit History
```bash
git log --oneline
```

### Add Specific Files
```bash
git add <file-name>
```

### Commit Changes
```bash
git commit -m "Your commit message"
```

### Push Changes
```bash
git push
```

### Pull Latest Changes
```bash
git pull
```

### Create a New Branch
```bash
git checkout -b feature/your-feature-name
```

### Switch Branches
```bash
git checkout main
```

### Merge Branch
```bash
git checkout main
git merge feature/your-feature-name
```

---

## Important Notes

1. **Never commit `.env` file** - It contains sensitive credentials
2. **Database files** (`.db`) are ignored - Don't commit user data
3. **Model files** - If models are large (>100MB), consider using Git LFS or storing them elsewhere
4. **Uploaded files** - User-uploaded prescriptions are ignored to keep repo clean

## If You Need to Update .gitignore Later

```bash
# Remove files from Git cache that are now in .gitignore
git rm -r --cached .
git add .
git commit -m "Update .gitignore"
git push
```

