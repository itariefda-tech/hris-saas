"""Keep long roster HTML intact in the Windows localhost browser harness."""


def buffer_roster_documents(context):
    # Chromium occasionally receives truncated HTML from the local development
    # server (ERR_CONTENT_LENGTH_MISMATCH). Fetch the real response completely;
    # preserve redirects, cookies, all application handlers, and UI assertions.
    def serve(route):
        if route.request.resource_type == 'document':
            route.fulfill(response=route.fetch(max_redirects=0))
        else:
            route.continue_()

    context.route('**/dashboard/admin/rosters**', serve)
