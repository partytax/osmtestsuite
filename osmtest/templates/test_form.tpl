% include('header.tpl')
<h1>{{heading}}</h1>
% if errors:
<div class="errors" role="alert">
  <strong>Please fix the following:</strong>
  <ul>
  % for error in errors:
    <li>{{error}}</li>
  % end
  </ul>
</div>
% end
<form method="post" action="{{action}}" class="stacked">
  <input type="hidden" name="_csrf" value="{{csrf}}">
  <label for="name">Friendly name</label>
  <input id="name" name="name" value="{{test['name']}}" required maxlength="200" autofocus>

  <label for="area_name">Area name (label only)</label>
  <input id="area_name" name="area_name" value="{{test['area_name']}}" required maxlength="200">
  <p class="help">This label is for people. The query itself selects the OSM boundary.</p>

  <label for="query">Plain Overpass query</label>
  <textarea id="query" name="query" rows="12" required spellcheck="false">{{test['query']}}</textarea>
  <p class="help">Count queries must start with <code>[out:json];</code> and end with <code>out count;</code>. Do not paste Overpass Turbo settings.</p>

  <div class="form-grid">
    <div>
      <label for="desired_result">Desired count</label>
      <input id="desired_result" name="desired_result" type="number" min="0" step="1" value="{{test['desired_result']}}" required>
    </div>
    <div>
      <label for="interval_seconds">Interval in seconds</label>
      <input id="interval_seconds" name="interval_seconds" type="number" min="1" step="1" value="{{test['interval_seconds']}}" required>
      <p class="help">86400 seconds is daily.</p>
    </div>
    <div>
      <label for="run_time_utc">First run time (UTC)</label>
      <input id="run_time_utc" name="run_time_utc" type="datetime-local" value="{{test['run_time_input']}}" required>
      <p class="help">The repeating interval stays anchored to this UTC time.</p>
    </div>
  </div>
  <label class="checkbox"><input type="checkbox" name="enabled" value="1" {{'checked' if test['enabled'] else ''}}> Enabled</label>
  <div class="actions">
    <button type="submit">Save test</button>
    <button type="submit" form="cancel-form">Cancel</button>
  </div>
</form>
<form id="cancel-form" method="get" action="{{'/tests/' + str(test['id']) if test.get('id') else '/'}}"></form>
% include('footer.tpl')
