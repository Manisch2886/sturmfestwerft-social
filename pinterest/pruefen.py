import sys,xml.etree.ElementTree as ET,re
t=open(sys.argv[1],encoding='utf-8').read()
r=ET.fromstring(t);assert r.tag=='rss' and r.get('version')=='2.0'
urls=re.findall(r'(?:url|href)="([^"]+)"|<link>([^<]+)</link>',t)
for a,b in urls:
    u=a or b;assert u.startswith('https://sturmfestwerft.de/'),u
assert not re.search(r'amazon|tag=|amzn',t,re.I)
print('OK items:',len(r.findall('.//item')))
