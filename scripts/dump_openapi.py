"""Print the API's OpenAPI schema as JSON, without a server: input for `make api-types`."""

import json

from our_pocket.interfaces.api.app import create_app

if __name__ == "__main__":
    print(json.dumps(create_app().openapi(), indent=2, sort_keys=True))
