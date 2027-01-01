% include('header.tpl')
<nav class="breadcrumb" aria-label="Breadcrumb">
  <a href="{{owner_path}}">{{test['owner_name']}}'s Tests</a>
  <span aria-hidden="true">/</span>
  <span>{{test['name']}}</span>
</nav>
<div class="page-heading">
  <div>
    <h1>{{test['name']}}</h1>
    <p>{{test['area_name']}} · {{test['test_type_name']}} · owned by {{test['owner_name']}}</p>
  </div>
  <div>{{'Enabled' if test['enabled'] else 'Disabled'}}</div>
</div>
% if is_owner:
<div class="controls" aria-label="Test controls">
  <form method="get" action="/tests/{{test['id']}}/edit" class="inline">
    <button type="submit">Edit</button>
  </form>
  <form method="post" action="/tests/{{test['id']}}/run" class="inline">
    <input type="hidden" name="_csrf" value="{{csrf}}">
    <button type="submit">Run now</button>
  </form>
  <form method="post" action="/tests/{{test['id']}}/toggle" class="inline">
    <input type="hidden" name="_csrf" value="{{csrf}}">
    <button type="submit">{{'Disable' if test['enabled'] else 'Enable'}}</button>
  </form>
  <form method="post" action="/tests/{{test['id']}}/delete" class="inline" onsubmit="return confirm('Delete this test and all of its runs?');">
    <input type="hidden" name="_csrf" value="{{csrf}}">
    <button type="submit" class="danger">Delete</button>
  </form>
</div>
% end
<section>
  <h2>Schedule</h2>
  <p>Every {{test['interval_seconds']}} seconds, anchored at <time data-local datetime="{{test['run_time_utc']}}">{{test['run_time_utc']}}</time>. Desired count: <strong>{{test['desired_result']}}</strong>.</p>
</section>
<details class="query">
  <summary>Overpass query</summary>
  <pre>{{test['query']}}</pre>
</details>
<section>
  <h2>Runs</h2>
  % if runs:
  <table>
    <thead>
      <tr><th scope="col">Completed</th><th scope="col">Result</th><th scope="col">Overpass server</th><th scope="col">Error</th></tr>
    </thead>
    <tbody>
    % for run in runs:
      <tr>
        <td><time data-local datetime="{{run['completed_at']}}">{{run['completed_at']}}</time></td>
        <td class="result-cell {{run['result'].lower()}}">
          {{run['result']}}
        </td>
        <td>
        % if run['endpoint_name']:
          {{run['endpoint_name']}}<br><small>{{run['endpoint_url']}}</small>
        % else:
          No endpoint, or endpoint deleted
        % end
        </td>
        <td>
        % if run['result'] == 'Error':
          <pre class="error-text">{{run['error_text'] or ''}}</pre>
        % else:
          —
        % end
        </td>
      </tr>
    % end
    </tbody>
  </table>
  % else:
    <p>No runs yet.</p>
  % end
</section>
% include('footer.tpl')
