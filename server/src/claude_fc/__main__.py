"""Allow running the package with ``python -m claude_fc``."""

import asyncio

from claude_fc.server import main

asyncio.run(main())
