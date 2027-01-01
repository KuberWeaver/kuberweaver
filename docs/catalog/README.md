# Catalog format

A module is a JSON file under `modules/ressources/` (kind `resource`) or
`modules/services/` (kind `service`):

```json
{
  "id": "example-vm",
  "version": "1.0.0",
  "owner": "nayren23",
  "parameters": {
    "name": {"type": "string", "required": true},
    "vcpus": {"type": "integer", "required": true}
  },
  "price": {"amount_minor": 0, "currency": "EUR"}
}
```

Supported parameter types are `string`, `integer` and `boolean`. `required`
defaults to `true`. An omitted or `null` `price` means the module is unpriced;
a price object with `amount_minor: 0` is an explicit zero.

A blueprint in `blueprints/` references exact module versions and declares
step dependencies. It is resolved in dependency order without performing any
action:

```json
{
  "id": "example-web",
  "version": "1",
  "owner": "EMRD95",
  "steps": [
    {
      "id": "http",
      "module": "example-http",
      "version": "1.0.0",
      "inputs": {"port": 8080},
      "requires": ["vm"]
    },
    {
      "id": "vm",
      "module": "example-vm",
      "version": "1.0.0",
      "inputs": {"name": "demo", "vcpus": 1}
    }
  ]
}
```

`app.catalog.load_catalog(root)` (run from `backend/`) loads and validates the definitions.
`Catalog.resolve_blueprint(id, version)` resolves exact module versions,
validates inputs and returns steps in dependency order. Errors are
`CatalogError` with a named code such as `unknown_module`, `unknown_version`,
`unknown_dependency`, `cycle` or `invalid_value`.
