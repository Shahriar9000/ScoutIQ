# GitHub steps
1. Extract the ZIP, open scoutiq in VS Code, open a terminal at repository root. Create a private empty repository named scoutiq at https://github.com/new (no README/license/gitignore).
2. Set Git identity if needed: `git config --global user.name "Your Name"` and `git config --global user.email "YOUR_EMAIL"`.
3. Run `git init`, `git branch -M main`, `git add .`, `git status`. Check no secrets/data are staged. `git commit -m "Initial ScoutIQ prototype"`.
4. Run `git remote add origin https://github.com/YOUR_USERNAME/scoutiq.git` then `git push -u origin main`. Authenticate using Git Credential Manager or GitHub CLI, not a password in the URL.
5. Verify files on GitHub. Grant instructor/TA access via repository Settings > Collaborators as required by course.
6. For each actual change: `git add .`, `git diff --cached`, `git commit -m "Describe actual change"`, `git push`. Do not fabricate development history.
7. After testing and final review: `git tag -a v1.0 -m "CMPT 732 submission"` and `git push origin v1.0`. Use the exact tag required by the instructor if different.
