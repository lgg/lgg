#!/usr/bin/env python3
"""Verify the explicit public catalog before publishing; never authenticate."""
import json,re,urllib.request,urllib.parse,sys
from pathlib import Path
data=json.loads(Path("docs/catalog.json").read_text())
projects=data["projects"]
assert len({p["slug"] for p in projects})==len(projects)
repos=set()
gists=set()
accounts=set()
for p in projects:
    for u in [p["url"],p["icon"],*[l["url"] for l in p["links"]],*p["screenshots"]]:
        if not u: continue
        a=urllib.parse.urlparse(u)
        assert a.scheme=="https" and not a.username and not a.password, "Unexpected URL"
        parts=a.path.strip("/").split("/")
        if a.hostname in {"github.com","raw.githubusercontent.com"}:
            if len(parts)==1 and a.hostname=="github.com":
                accounts.add(parts[0])
            else:
                assert len(parts)>=2
                repos.add("/".join(parts[:2]))
        elif a.hostname=="gist.github.com":
            assert len(parts)==2
            gists.add(parts[-1])
        elif a.hostname=="lgg.github.io":
            assert parts[0]
            repos.add("lgg/"+parts[0])
        else:
            raise ValueError("Unapproved URL origin")
def public(path):
    req=urllib.request.Request("https://api.github.com/"+path,headers={"Accept":"application/vnd.github+json","User-Agent":"lgg-public-catalog"})
    with urllib.request.urlopen(req,timeout=15) as res: return json.load(res)
for repo in sorted(repos):
    result=public("repos/"+repo)
    assert result.get("private") is False and result.get("visibility")=="public", "Repository not confirmed public"
for account in sorted(accounts):
    assert public("users/"+account).get("login","").lower()==account.lower(), "Account not confirmed public"
for gist in sorted(gists):
    assert public("gists/"+gist).get("public") is True, "Gist not confirmed public"
print(f"Verified {len(projects)} public catalog entries")
