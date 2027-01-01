% include('header.tpl')
<div class="page-heading">
  <div>
    <h1>{{profile_user['username']}}'s Tests</h1>
    <p>Scheduled Overpass queries and their most recent results.</p>
  </div>
  % if is_owner:
    <form method="get" action="/tests/new">
      <button type="submit">Create a test</button>
    </form>
  % end
</div>
% if tests:
  % if enabled_tests:
    % include('test_table.tpl', tests=enabled_tests, table_class='')
  % end
  % if disabled_tests:
    <h2>Disabled tests</h2>
    % include('test_table.tpl', tests=disabled_tests, table_class='disabled-tests')
  % end
% else:
<div class="empty">
  <h2>No tests yet</h2>
  <p>A test checks that an Overpass count still has the value you expect.</p>
</div>
% end
% include('footer.tpl')
