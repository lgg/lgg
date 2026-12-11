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
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor

class PublicPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta={}
        self.links=set()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and "name" in a:
            self.meta[a["name"]]=a.get("content","")
        if tag=="a" and "href" in a:
            self.links.add(a["href"])

def page(url):
    # Anonymous GitHub HTML uses a separate public surface from the
    # heavily rate-limited unauthenticated REST API on shared CI runners.
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; LGG-public-catalog/1.0)","Accept":"text/html"})
    with urllib.request.urlopen(req,timeout=25) as res:
        assert res.status==200 and res.geturl().startswith(("https://github.com/","https://gist.github.com/"))
        parser=PublicPage()
        parser.feed(res.read().decode("utf-8"))
        return parser

def check_repo(repo):
    meta=page("https://github.com/"+repo).meta
    assert meta.get("octolytics-dimension-repository_public")=="true" and meta.get("octolytics-dimension-repository_nwo","").lower()==repo.lower(), "Repository not confirmed public"

with ThreadPoolExecutor(max_workers=4) as executor:
    list(executor.map(check_repo,sorted(repos)))
for account in sorted(accounts):
    page("https://github.com/"+account)
# A secret gist can be reachable by its direct URL. Require inclusion in
# its owner's anonymous public listing instead of merely a successful GET.
owners={}
for p in projects:
    u=urllib.parse.urlparse(p["url"])
    if u.hostname=="gist.github.com":
        owner,gist=u.path.strip("/").split("/")
        owners.setdefault(owner,set()).add(gist)
for owner,remaining in owners.items():
    for index in range(1,21):
        listing=page("https://gist.github.com/"+owner+"?page="+str(index))
        remaining={g for g in remaining if "/"+owner+"/"+g not in listing.links}
        if not remaining: break
    assert not remaining, "Gist not confirmed in public listing"
print(f"Verified {len(projects)} public catalog entries")
