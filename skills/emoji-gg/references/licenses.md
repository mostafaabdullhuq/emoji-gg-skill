# Licensing and attribution for emoji.gg assets

emoji.gg content is community-uploaded. Each asset's detail page carries its own license block; that block, not this summary, governs the asset. Always read it (`detail` command or `--details` on download) before recommending an asset, and keep the generated `manifest.json` + `credits.md` with the files.

## License types seen on detail pages

- **Basic License** — permission to use the emoji on Discord, Slack, and any other platform where the user is not charged for access to the emoji. Free community use (a Discord server, a Slack workspace, a personal chat, a free app feature) fits. Charging for access to the emoji itself does not.
- **Basic with credits License** — same grant, plus a duty to credit or attribute the original author appropriately. The CLI's `credits.md` records author + source page for every file; keep it in the repo/product credits and credit in-product where the asset is displayed.
- **Marketplace / premium** — emoji.gg's Marketplace sells premium emotes with a license for streaming. Treat marketplace assets as purchase-gated: do not download around the gate, and do not present them as free.

If the license block is missing or unclear, treat the asset as "see detail page" and do not clear it for anything beyond personal/community chat use.

## What needs a harder look

- Paid products, paid tiers, merch, ads, monetized streams/videos, and app-store submissions: the basic grant is written around not charging for access to the emoji. Get the creator's or emoji.gg's permission, or buy a marketplace license, before shipping.
- Trademarked or copyrighted characters (anime, games, brands, sports): the uploader's license cannot grant rights they do not own. Flag this for commercial use even when the detail page says Basic.
- Redistribution: sharing a sticker pack with friends or a server is normal use. Republishing the assets as your own pack, dataset, or directory is not. The developer API agreement explicitly forbids using API data to create a competing emoji-listing service.

## Attribution practice

- Keep `credits.md` beside the assets; it lists name, slug, author, detail-page URL, and license per file.
- Markdown/HTML embeds from the manifest link back to the detail page. Prefer them in docs and READMEs.
- When an asset is displayed in a product UI, a credits screen naming the creator and emoji.gg satisfies the credits license in most community contexts; keep the manifest as the underlying record.

## Removal

Creators retain ownership of what they submit and grant emoji.gg a license to distribute it (Terms: https://emoji.gg/terms). Copyright reports go through https://emoji.gg/content. If a creator or emoji.gg asks for removal, delete the file and its manifest entry promptly.
