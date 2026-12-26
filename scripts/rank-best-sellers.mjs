// Ranks products by units sold and writes custom.sales_rank, which drives the
// Best Sellers collection (rule: sales_rank > 0 AND sales_rank < 25).
//
// Shopify's collection rules can't read sales, so this runs once a day:
//   1. ShopifyQL: net units sold per product over the last WINDOW_DAYS.
//   2. The top TOP_N active products get ranks 1..TOP_N.
//   3. Every other product that still carries a rank is reset to 0, so it
//      drops out of the collection.
//
// Env:
//   SHOPIFY_STORE          your-store.myshopify.com (a leading https:// or a
//                          trailing slash is tolerated)
//   Access, one of:
//   SHOPIFY_CLIENT_ID      Client ID and secret of a Dev Dashboard app installed
//   SHOPIFY_CLIENT_SECRET  on the store, with read_reports, read_products and
//                          write_products. The job exchanges them for a 24-hour
//                          token each run (client credentials grant). Shopify no
//                          longer lets stores create admin-created custom apps
//                          (since 1 Jan 2026), so this is the way for a new setup.
//   SHOPIFY_ADMIN_TOKEN    or the Admin API token (shpat_...) of an existing
//                          admin-created custom app with the same scopes.
//   WINDOW_DAYS          default 90
//   TOP_N                default 24
//   DRY_RUN              "1" prints the ranking without writing
//
// Node 20+, no dependencies.

const STORE = (process.env.SHOPIFY_STORE || '').trim().replace(/^https?:\/\//i, '').replace(/\/+$/, '');
const CLIENT_ID = (process.env.SHOPIFY_CLIENT_ID || '').trim();
const CLIENT_SECRET = (process.env.SHOPIFY_CLIENT_SECRET || '').trim();
let TOKEN = (process.env.SHOPIFY_ADMIN_TOKEN || '').trim();
const API = process.env.SHOPIFY_API_VERSION || '2025-10';
const WINDOW_DAYS = Number(process.env.WINDOW_DAYS || 90);
const TOP_N = Number(process.env.TOP_N || 24);
const DRY_RUN = process.env.DRY_RUN === '1';

if (!STORE || !(TOKEN || (CLIENT_ID && CLIENT_SECRET))) {
  console.error('SHOPIFY_STORE must be set, with either SHOPIFY_CLIENT_ID and SHOPIFY_CLIENT_SECRET, or SHOPIFY_ADMIN_TOKEN.');
  process.exit(1);
}
if (!/^[a-z0-9][a-z0-9-]*\.myshopify\.com$/i.test(STORE)) {
  console.error(`SHOPIFY_STORE should be the shop's myshopify address, e.g. your-store.myshopify.com (got "${STORE}").`);
  process.exit(1);
}
if (!Number.isInteger(WINDOW_DAYS) || WINDOW_DAYS < 7 || WINDOW_DAYS > 365) {
  console.error('WINDOW_DAYS must be a whole number between 7 and 365.');
  process.exit(1);
}
if (!Number.isInteger(TOP_N) || TOP_N < 1 || TOP_N > 24) {
  // The collection rule is "rank < 25"; a larger TOP_N would write ranks the
  // collection silently ignores.
  console.error('TOP_N must be a whole number between 1 and 24.');
  process.exit(1);
}

// Client credentials grant: the app's own ID and secret buy a token for this
// store, valid for 24 hours, so one per run is enough. The token is never
// printed.
if (!TOKEN) {
  const res = await fetch(`https://${STORE}/admin/oauth/access_token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'client_credentials', client_id: CLIENT_ID, client_secret: CLIENT_SECRET }),
  });
  if (!res.ok) {
    console.error(`Token request failed (${res.status}). Check that the app is installed on ${STORE} and that SHOPIFY_CLIENT_ID and SHOPIFY_CLIENT_SECRET are its current credentials.`);
    process.exit(1);
  }
  const body = await res.json();
  TOKEN = body.access_token;
  if (!TOKEN) {
    console.error('Token request returned no access token.');
    process.exit(1);
  }
  const granted = String(body.scope || '').split(',').map((x) => x.trim()).filter(Boolean);
  const missing = ['read_reports', 'read_products', 'write_products'].filter((x) => !granted.includes(x));
  if (granted.length && missing.length) console.warn(`Warning: the app's installation lacks ${missing.join(', ')}.`);
}

async function gql(query, variables = {}) {
  const res = await fetch(`https://${STORE}/admin/api/${API}/graphql.json`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Shopify-Access-Token': TOKEN },
    body: JSON.stringify({ query, variables }),
  });
  if (!res.ok) throw new Error(`Shopify API ${res.status}: ${await res.text()}`);
  const body = await res.json();
  if (body.errors) throw new Error(JSON.stringify(body.errors));
  return body.data;
}

// 1. Units sold per product.
async function unitsSold() {
  const q = `FROM sales SHOW net_items_sold GROUP BY product_id SINCE -${WINDOW_DAYS}d UNTIL today ORDER BY net_items_sold DESC LIMIT 500`;
  const data = await gql(
    `query($q: String!) { shopifyqlQuery(query: $q) { parseErrors tableData { columns { name } rows } } }`,
    { q },
  );
  const r = data.shopifyqlQuery;
  if (r.parseErrors && r.parseErrors.length) throw new Error('ShopifyQL: ' + r.parseErrors.join('; '));
  const cols = r.tableData.columns.map((c) => c.name);
  const rows = typeof r.tableData.rows === 'string' ? JSON.parse(r.tableData.rows) : r.tableData.rows;
  const units = new Map();
  for (const row of rows) {
    // Rows come back either as arrays (column order) or as objects keyed by column.
    const get = (name) => (Array.isArray(row) ? row[cols.indexOf(name)] : row[name]);
    const id = String(get('product_id') ?? '').replace(/\D/g, '');
    const n = Number(get('net_items_sold') ?? 0);
    if (id && n > 0) units.set(id, n);
  }
  return units;
}

// 2. Every product: status and current rank.
async function products() {
  const out = [];
  let after = null;
  do {
    const data = await gql(
      `query($after: String) { products(first: 250, after: $after) {
          pageInfo { hasNextPage endCursor }
          nodes { id title status rank: metafield(namespace: "custom", key: "sales_rank") { value } } } }`,
      { after },
    );
    out.push(...data.products.nodes);
    after = data.products.pageInfo.hasNextPage ? data.products.pageInfo.endCursor : null;
  } while (after);
  return out;
}

async function main() {
  const [units, all] = await Promise.all([unitsSold(), products()]);
  const active = all.filter((p) => p.status === 'ACTIVE');
  const ranked = active
    .map((p) => ({ ...p, units: units.get(p.id.split('/').pop()) || 0 }))
    .filter((p) => p.units > 0)
    .sort((a, b) => b.units - a.units || a.title.localeCompare(b.title))
    .slice(0, TOP_N);

  const want = new Map(ranked.map((p, i) => [p.id, i + 1]));
  const writes = [];
  for (const p of all) {
    const current = Number(p.rank?.value || 0);
    const next = want.get(p.id) || 0;
    if (current !== next && !(current === 0 && next === 0)) writes.push({ id: p.id, title: p.title, next });
  }

  console.log(`Window ${WINDOW_DAYS} days, top ${TOP_N}:`);
  ranked.forEach((p, i) => console.log(`${String(i + 1).padStart(2)}  ${String(p.units).padStart(4)}  ${p.title}`));
  console.log(`${writes.length} rank change(s).`);
  if (DRY_RUN || writes.length === 0) return;

  for (let i = 0; i < writes.length; i += 25) {
    const batch = writes.slice(i, i + 25).map((w) => ({
      ownerId: w.id, namespace: 'custom', key: 'sales_rank', type: 'number_integer', value: String(w.next),
    }));
    const data = await gql(
      `mutation($m: [MetafieldsSetInput!]!) { metafieldsSet(metafields: $m) { userErrors { field message } } }`,
      { m: batch },
    );
    const errs = data.metafieldsSet.userErrors;
    if (errs.length) throw new Error(JSON.stringify(errs));
  }
  console.log('Ranks written.');
}

main().catch((e) => {
  console.error(e.message || e);
  process.exit(1);
});
