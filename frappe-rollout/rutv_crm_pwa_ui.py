from pathlib import Path


def replace(path, before, after):
    source = path.read_text(encoding="utf-8")
    if source.count(before) != 1:
        raise RuntimeError(f"Unexpected source in {path}: {before}")
    path.write_text(source.replace(before, after, 1), encoding="utf-8")


frontend = Path("apps/crm/frontend")
manifest = frontend / "vite.config.js"
replace(manifest, "        manifest: {\n", """        manifestFilename: 'rutv-crm.webmanifest',
        manifest: {
          id: '/crm',
          scope: '/',
""")
replace(manifest, """          name: 'Frappe CRM',
          short_name: 'Frappe CRM',
          start_url: '/crm',
          description:
            'Modern & 100% Open-source CRM tool to supercharge your sales operations',""",
        """          name: 'RuTV CRM',
          short_name: 'RuTV CRM',
          start_url: '/login?redirect-to=%2Fcrm',
          description: 'RuTV customer relationship management',
          theme_color: '#ffffff',""")
for size in (192, 512):
    for purpose in ("any", "maskable"):
        replace(manifest, f"""              src: '/assets/crm/manifest/manifest-icon-{size}.maskable.png',
              sizes: '{size}x{size}',
              type: 'image/png',
              purpose: '{purpose}',""",
                f"""              src: '/assets/crm/rutv-brand/icon-{size}-{purpose}.png',
              sizes: '{size}x{size}',
              type: 'image/png',
              purpose: '{purpose}',""")

shell = frontend / "index.html"
replace(shell, "<title>Frappe CRM</title>", "<title>RuTV CRM</title>")
replace(shell, 'name="apple-mobile-web-app-title" content="Frappe CRM"',
        'name="apple-mobile-web-app-title" content="RuTV CRM"')
replace(shell, """      type="image/png"
      sizes="196x196"
      href="/assets/crm/manifest/apple-icon-180.png"
    />
    <link
      rel="apple-touch-icon"
      href="/assets/crm/manifest/apple-icon-180.png"
""", """      type="image/x-icon"
      href="/assets/crm/rutv-brand/favicon.ico"
    />
    <link
      rel="apple-touch-icon"
      href="/assets/crm/rutv-brand/icon-192-any.png"
""")

login = Path("apps/frappe/frappe/www/login.html")
replace(login, '{% block head_include %}\n', '''{% block favicon %}
<link rel="icon" type="image/x-icon" href="/assets/crm/rutv-brand/favicon.ico">
{% endblock %}

{% block head_include %}
<link rel="manifest" href="/assets/crm/frontend/rutv-crm.webmanifest">
''')
