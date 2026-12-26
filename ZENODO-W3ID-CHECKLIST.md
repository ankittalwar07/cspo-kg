# Release checklist (about one hour of your time, all free)

Everything in this folder is ready to push. First replace `GITHUB_USER` with your GitHub user
name (it appears in `CITATION.cff`, `w3id/.htaccess` and `w3id/README.md`). From this folder:

```
grep -rl GITHUB_USER . | xargs sed -i 's/GITHUB_USER/your-user-name/g'
```

## 1. GitHub (15 minutes)

1. On github.com, create a new public repository named `cspo-kg`, with no README, license or
   .gitignore (this folder has them).
2. From this folder:
   ```
   git init
   git add .
   git commit -m "CSPO-KG v0.2.0"
   git branch -M main
   git remote add origin https://github.com/your-user-name/cspo-kg.git
   git push -u origin main
   ```
3. Settings, Pages: Source "Deploy from a branch", branch `main`, folder `/docs`. After a minute
   `https://your-user-name.github.io/cspo-kg/` shows the ontology page.
4. Optional: in `CITATION.cff`, uncomment the `orcid` line and add your ORCID.

## 2. Zenodo DOI (15 minutes)

1. Sign in to zenodo.org with your GitHub account.
2. Account menu, GitHub: switch on `cspo-kg`.
3. On GitHub, create a release: tag `v0.2.0`, title `CSPO-KG v0.2.0`. Zenodo archives it and
   mints a DOI within minutes (`.zenodo.json` fills in the record).
4. Copy the DOI that covers all versions (the "concept" DOI). Put it in:
   - `CITATION.cff` (`doi:` line) and `README.md` (Persistent identifiers), then push;
   - the paper: `eswa/main.tex`, Data availability statement (search for `Zenodo DOI` and
     `repository URL`).

## 3. w3id (10 minutes, then review can take a few days)

1. Fork github.com/perma-id/w3id.org.
2. In your fork, add a folder `cspolicy` holding `w3id/.htaccess` and `w3id/README.md` from here.
3. Open a pull request titled "Add cspolicy". The maintainers usually merge within days.
4. When merged, check:
   ```
   curl -sI https://w3id.org/cspolicy/ontology
   curl -sI -H "Accept: text/turtle" https://w3id.org/cspolicy/ontology
   ```
   The first should point to the GitHub Pages page, the second to the raw Turtle file.

## 4. Before you submit the paper

- The paper already cites `https://w3id.org/cspolicy/ontology`; nothing changes if the w3id PR
  is still open at submission, but say so in the cover letter only if a reviewer asks.
- Replace `results/audit/audit_v1.md` with your checked labels, push, and make a new GitHub
  release (`v0.2.1`) so Zenodo archives the checked version.
