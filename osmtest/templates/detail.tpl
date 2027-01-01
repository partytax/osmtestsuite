% include('header.tpl')
<div class="page-heading">
  <div>
    <h1>{{test['name']}}</h1>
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
  <h2>Configuration</h2>
  <table class="configuration">
    <tbody>
      <tr><th scope="row">Location</th><td>{{test['area_name']}}</td></tr>
      <tr><th scope="row">Type</th><td>{{test['test_type_name']}}</td></tr>
      <tr><th scope="row">Cadence</th><td>Every {{test['interval_seconds']}} seconds</td></tr>
      <tr><th scope="row">Anchor time</th><td><time data-local datetime="{{test['run_time_utc']}}">{{test['run_time_utc']}}</time></td></tr>
      <tr><th scope="row">Desired result</th><td>{{test['desired_result']}}</td></tr>
      <tr><th scope="row">Owner</th><td><a href="{{owner_path}}">{{test['owner_name']}}</a></td></tr>
    </tbody>
  </table>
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
      <tr><th scope="col">Completed</th><th scope="col">Desired</th><th scope="col">Actual</th><th scope="col">Result</th><th scope="col">Overpass server</th><th scope="col">Error</th></tr>
    </thead>
    <tbody>
    % for run in runs:
      <tr>
        <td><time data-local datetime="{{run['completed_at']}}">{{run['completed_at']}}</time></td>
        <td>{{run['desired_result'] if run['desired_result'] is not None else '—'}}</td>
        <td>{{run['actual_result'] if run['actual_result'] is not None else '—'}}</td>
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
