"""Download the public symbol lists used by match_libraries.py into refs/ (names, addresses and sizes; no game code).

Usage:  python -I tools/fetch_refs.py
"""
import json
import os
import subprocess
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOS = '''dxgamer955/cvrebirth-decomp-and-pc-port koopthekoopa/wii-ipl xbret/xenoblade yannicksuter/mscharged-decomp
doldecomp/brawl doldecomp/ogws zeldaret/ss Cenzo239/radiant-dawn-decomp Swiftshine/key ricky074game/marioparty9
hotlandsoftware/wii-news-channel'''.split()


def get(url):  # curl: this Python install does not find the root certificates
    return subprocess.run(['curl', '-sSLf', '--max-time', '60', '-H', 'User-Agent: curl', url],
                          check=True, stdout=subprocess.PIPE).stdout


os.makedirs(os.path.join(ROOT, 'refs'), exist_ok=True)
for repo in REPOS:
    branch = json.loads(get('https://api.github.com/repos/' + repo))['default_branch']
    tree = json.loads(get('https://api.github.com/repos/%s/git/trees/%s?recursive=1' % (repo, branch)))['tree']
    paths = [x['path'] for x in tree if x['path'].endswith(('symbols.txt', 'splits.txt')) and x['path'].count('/') <= 3][:12]
    for path in paths:
        data = get('https://raw.githubusercontent.com/%s/%s/%s' % (repo, branch, urllib.parse.quote(path)))
        with open(os.path.join(ROOT, 'refs', repo.split('/')[1] + '__' + path.replace('/', '_')), 'wb') as f:
            f.write(data)
    print(repo, len(paths))
