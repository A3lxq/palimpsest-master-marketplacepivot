# Palimpsest Retail -- Build Four: The Marketplace Pivot

![banner](banner.jpeg)

**Difficulty: Master tier.** The fourth box of **Palimpsest Retail**,
an 8-tier web-vulnerability game -- a separate ladder from
[The Halcyon Protocol](https://github.com/A3lxq?tab=repositories&q=synnefo-)
series, telling one escalating security audit of a fictional
e-commerce platform that's been relaunched eight times in eight years
and never once decommissioned the previous build.

This box: Palimpsest opens its platform to third-party sellers. A
seller product-image uploader with no real content-type/extension
validation, a seller dashboard API with a reflected-Origin /
credentials-true CORS misconfiguration, and a checkout flow that
trusts whatever price and quantity the client submits instead of the
real catalog -- leaking credentials, an SSH foothold, and a
sudo/GTFOBins (`tar`) privilege escalation. 10 real flags, no decoys.

> "How many more times does 'pivot' get used as a word for 'paint'?"
> — see [`STORY.md`](STORY.md) for the full case file.

## Running it

This box is built and provisioned per-team by
[ctf-orchestrator](https://github.com/A3lxq/CTF-orchestrator) (Docker
or Kubernetes backend) -- this repo holds the box's own source
(`docker/Dockerfile`, `docker/entrypoint.sh`, the per-team
`CTF_SECRET`/HMAC flag scheme) which the orchestrator pulls in as a git
submodule under its own `boxes-src/palimpsest-master-marketplacepivot/`.

To build and run it standalone for testing (run from this repo's root):
```bash
docker build -t ctf-boxes/palimpsest-master-marketplacepivot:latest -f docker/Dockerfile .
docker run -d -e CTF_SECRET=<any-string> -p 5000:5000 -p 22:22 \
    ctf-boxes/palimpsest-master-marketplacepivot:latest
```

It's also available as a standalone VM/OVA -- see [`vm/README.md`](vm/README.md).

## Flag format

`HLC{xxxxxxxxxx}` — submit exactly as found.

## Rules

- No decoy flags: everything matching the flag format is real and counts.
- Some things in this box are honeypots — red herrings that cost you time,
  not flags. Nothing shaped like a flag is fake.
- Don't attack this box over a shared or public network.

## More

- [`STORY.md`](STORY.md) — the in-universe case file
