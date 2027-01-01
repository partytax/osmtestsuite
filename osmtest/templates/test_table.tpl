<table class="tests {{table_class}}">
  <thead>
    <tr>
      <th scope="col">Name</th>
      <th scope="col">Area</th>
      <th scope="col">Type</th>
      <th scope="col">Latest desired</th>
      <th scope="col">Latest actual</th>
      <th scope="col">Result</th>
      <th scope="col">Latest run</th>
    </tr>
  </thead>
  <tbody>
  % for test in tests:
    <tr>
      <td><a href="/tests/{{test['id']}}">{{test['name']}}</a></td>
      <td>{{test['area_name']}}</td>
      <td>{{test['test_type_name']}}</td>
      <td>{{test['latest_desired_result'] if test['latest_desired_result'] is not None else '—'}}</td>
      <td>{{test['latest_actual_result'] if test['latest_actual_result'] is not None else '—'}}</td>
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
