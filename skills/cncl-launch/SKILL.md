---
name: cncl-launch
description: "Launch a project on cncl.co: give it a subdomain, list it, make it the latest."
---

# cncl.co Launch

`cncl.co` temporarily redirects to the latest project. `projects.cncl.co` lists
them all. Both are built from `projects.json` in the private repo
`vorpus/cncl-home`, which deploys on push to `main`. Each project's permanent
link is `<name>.cncl.co`.

The user saying a project is live, or should be the latest, is the go-ahead for
every step. List it without changing `latest` if they say so.

## 1. Give it an address

Skip if `https://<name>.cncl.co` already opens the project.

**On Vercel.** A catch-all `*` DNS record already points at Vercel, so only the
project needs the name:

```bash
vercel project ls --scope <team>   # check each team in `vercel teams ls`
vercel api /v10/projects/<project>/domains -X POST -F name=<name>.cncl.co --scope <team>
```

Expect `"verified": true`. If it is false, the response lists a TXT record: give
it to the user to add. This is most likely on a team other than the one that owns
`cncl-home`. Free Vercel is for non-commercial projects only.

**Hosted elsewhere.** Add the domain at that host, then give the user the exact
record (type, name, value) to add.

DNS is at Squarespace, and only the user can edit it. Never move the nameservers:
email and other sites depend on them.

## 2. List it

In an up-to-date checkout of `cncl-home` (`gh repo clone vorpus/cncl-home` if
there isn't one), edit only `projects.json`:

```json
{
  "name": "New Thing",
  "description": "One plain sentence, taken from the project's README.",
  "url": "https://newthing.cncl.co",
  "launched": "YYYY-MM-DD"
}
```

- Add the entry to `projects`; order doesn't matter.
- Set `latest` to the project's address. To go back to an older project, change
  only `latest`. For the list itself, use `https://projects.cncl.co`.
- Run `npm test && npm run build`, then commit and push to `main`. A bad file
  fails the build and leaves the live site as it was.

Do this only after the project's own address opens, or `cncl.co` sends people to
an error page.

## 3. Check

```bash
curl -sI https://<name>.cncl.co | head -1                 # 200
curl -sI https://cncl.co | grep -iE '^HTTP|^location'     # 307 to the latest
curl -s https://projects.cncl.co | grep -c "New Thing"    # 1 or more
```

The certificate for a new address can take up to a minute. Keep the redirect at
307: browsers remember a permanent one and would stay on the old project.

## Retiring a project

Remove its entry, and change `latest` first if it points there. Then remove the
domain from its host. Ask before deleting a database or anything else that can't
be restored.
