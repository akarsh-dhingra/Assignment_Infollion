## Challenge 1 : Unable to setup the project locally 
The main challenge that I faced upfront was that in oracle.py file module provided Lines 14-18 
i.e. 
_BLOB = (
    "4wAAAAAAAAAAAAAAAAIAAAAAAAAA8xIAAACXAGQAZAFsAFoAZAKEAFoBeQEpA+kAAAAATmMFAAAAAAAAAAAAAAAEAAAAAwAAAPO4AAAAlwB0AQAAAAAAAAAAagIAAAAAAAAAAAAAAAAAAAAAAAB8AGQBegUAAKsBAAAAAAAAZAF6CwAAfQV8BWQCegUAAHwBZAN6BQAAegAAAH0GfAJkBGsoAAByBnwGZAV6EgAAfQZuCnwCZAZrKAAAcgV8BmQHeg0AAH0GfAZkCGtEAAByBXwGZAl6EgAAfQZ8BGQKaygAAHIFfAZkC3oXAAB9BnQFAAAAAAAAAAB8BmQBqwIAAAAAAABTACkMTukCAAAAZwAAAAAAAERAZwAAAAAAAARA2gtlbGVjdHJvbmljc2fNzMzMzMz0P9oHZnJhZ2lsZWcAAAAAAMBiQGkgAwAAZ83MzMzMzOw/2glXRUxDT01FMTBnAAAAAAAAWUApA9oEbWF0aNoEY2VpbNoFcm91bmQpB9oJd2VpZ2h0X2tn2gtkaXN0YW5jZV9rbdoIY2F0ZWdvcnnaB2V4cHJlc3PaBmNvdXBvbtoBd9oFcHJpY2VzBwAAACAgICAgICD6CDxvcmFjbGU+2gVfaW1wbHITAAAAAgAAAHN7AAAAgADkCAyPCYkJkCmYYZEt0wggoDHRCCSAQeAMDZAEiUiQe6BT0Rco0QwogEXgBw+QPdIHINgIDZATiQyJBdgJEZBZ0gke2AgNkBWJDogF4AcMiHOCe9gIDZAUiQ2IBeAHDZAb0gcc2AgNkBWJDogF5AsQkBWYAYs/0AQa8wAAAAApAnIIAAAAchMAAACpAHIUAAAAchIAAAD6CDxtb2R1bGU+chYAAAABAAAAcw0AAADwAwEBAdsAC/MCEQEbchQAAAA="
)
_ns = {}
exec(_m.loads(_b64.b64decode(_BLOB)), _ns)
_impl = _ns["_impl"]
They hold a base64-encoded, marshal-serialized Python code object (i.e. pre-compiled bytecode), which gets exec()'d to materialize the hidden _impl function. This is CPython's internal bytecode serialization format — and critically, marshal is not stable across Python versions. The docs explicitly warn it's version- and even build-specific.

I used Cursor as my coding assistant and It came up with this conclusion with a number of Hypothesis 
and while debugging all those hypothesis these two happend to be true 

H1
Blob was compiled by a newer Python whose code-object marshal layout is unreadable by your Python 3.9.6 → clean ValueError
CONFIRMED
H2
An even newer Python (3.13) can structurally parse the object, but its bytecode opcodes don't match 3.13's interpreter → crash instead of exception
CONFIRMED

Also for reference you can check the Evidence (from .cursor/debug-d6edf2.log)

For my current and latest python version that I was using on my mac machine 3.9.6 it failed immediately and gave something like this "bad marshal data (unknown type code)". This matches my error exactly. Code objects only gained fields like co_qualname and co_exceptiontable in Python 3.11; 3.9's older unmarshaller doesn't know how to read that layout at all.

## Response:
However python 3.13.5 which I may have used earlier in some other personal project on the machine was also instadn via anaconda and it happened to run which is maybe due to the marshal is using the prior version and not the latest one and this is what cursor told the reason for it 
Python 3.13.5 (Anaconda): marshal.loads succeeds — it returns a valid-looking <code object <module> ...> — because 3.13 can still parse the newer 3.11+-style structure. But when I then exec()'d that code object (importing oracle for real), it segfaulted (exit code 139), both on plain import and on calling quote(). This matches your terminal history where python oracle.py segfaulted.
