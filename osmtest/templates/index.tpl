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
<table>
  <thead>
    <tr>
      <th scope="col">Name</th>
      <th scope="col">Area</th>
      <th scope="col">Type</th>
      <th scope="col">State</th>
      <th scope="col">Latest result</th>
      <th scope="col">Latest run</th>
    </tr>
  </thead>
  <tbody>
  % for test in tests:
    <tr>
      <td><a href="/tests/{{test['id']}}">{{test['name']}}</a></td>
      <td>{{test['area_name']}}</td>
      <td>{{test['test_type_name']}}</td>
      <td>{{'Enabled' if test['enabled'] else 'Disabled'}}</td>
      <td class="result-cell {{test['result'].lower() if test['result'] else 'never'}}">
        {{test['result'] or 'Not run'}}
      </td>
      <td>
      % if test['completed_at']:
        <time data-local datetime="{{test['completed_at']}}">{{test['completed_at']}}</time>
      % else:
        —
      % end
      </td>
    </tr>
  % end
  </tbody>
</table>
% else:
<div class="empty">
  <h2>No tests yet</h2>
  <p>A test checks that an Overpass count still has the value you expect.</p>
</div>
% end
% include('footer.tpl')
