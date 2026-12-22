# The mailbox for private copies of papers

Curating a paper again, when SCALE's schema or a model improves, needs the paper. catal-commons is public and holds only
what was derived from it, and the graph explorer keeps no paper. With this mailbox set up, **Contribute** shows a
box, ticked by default, that lets the maintainers keep a private copy. A contributor who does not want that unticks it;
the contribution is the same either way.

    the contributor's browser  ->  this mailbox  <-  the maintainers' computer
      PDF and page text, after       a private         asks every few minutes, checks and
      a GitHub sign-in and a tick    bucket            files each paper, then empties it

Neither side can reach the other: the page is static, and the computer may sit behind a campus network. No VPN, no
open port and no campus password is involved.

- **Never public.** No address of the mailbox returns a paper without the key. Nothing of it is committed.
- **Open access only, at first.** `ACCEPT` is `open` unless set: the mailbox reads the DOI's Crossref record itself and
  refuses a paper with no Creative Commons licence. A contributor's agreement does not cover a publisher's rights, so
  set it to `any` only once your library or counsel says you may receive the others.
- **The GitHub token.** The page sends the contribution's token once, so that the mailbox knows the login; the mailbox
  asks GitHub who it is and neither stores nor logs it.
- **What is kept**: the PDF, its page text, DOI, title, year, authors, journal, licence, digests, the login, and the
  words agreed to with the time.

## Setting it up (done by a person)

With a Cloudflare account and [wrangler](https://developers.cloudflare.com/workers/wrangler/); R2 storage has to be turned
on in the account first (it may ask for a payment method, whatever is used):

```bash
cd service/source-mailbox
npx wrangler r2 bucket create scale-source-mailbox
npx wrangler deploy
npx wrangler secret put MAILBOX_KEY            # a long random key: openssl rand -hex 32
```

Then set `window.SCALE_MAILBOX_URL` in `site/config.js` to the worker's URL, by a pull request. Empty, nothing is asked
and no paper leaves the page.

## On the computer that keeps the papers

```bash
export SCALE_MAILBOX_URL=https://scale-source-mailbox.<account>.workers.dev
export SCALE_MAILBOX_KEY_FILE=~/.config/scale/mailbox-key      # the same key, chmod 600
export SCALE_WEB_ARCHIVE=~/scale-papers                        # private, outside any repository, backed up
cd service && python -m scaleweb.mailbox --watch 300
```

[`scaleweb/mailbox.py`](../scaleweb/mailbox.py) files each paper in the archive that `--recurate` reads
([`scaleweb/archive.py`](../scaleweb/archive.py)) and lists them in `index.csv` (DOI, title, year, authors, journal,
folder), to match them to an index of the literature. `--forget FOLDER --by LOGIN` deletes a copy whose contributor asks.
A second copy elsewhere (a cluster's project folder) is a copy of that folder, `rsync -a`.
