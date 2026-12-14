import script from "./install.sh";

export default {
  fetch: () => new Response(script, { headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "max-age=300" } }),
};
