% include('header.tpl')
<h1>{{heading}}</h1>
% if errors:
<div class="errors" role="alert">
  <ul>
  % for error in errors:
    <li>{{error}}</li>
  % end
  </ul>
</div>
% end
<form method="post" action="{{action}}" class="stacked">
  <input type="hidden" name="_csrf" value="{{csrf}}">
  <label for="name">Name</label>
  <input id="name" name="name" value="{{endpoint['name']}}" required maxlength="200" autofocus>
  <label for="url">Overpass interpreter URL</label>
  <input id="url" name="url" type="url" value="{{endpoint['url']}}" required maxlength="2048">
  <p class="help">For example: https://overpass-api.de/api/interpreter</p>
  <div class="actions">
    <button type="submit">Save server</button>
    <button type="submit" form="cancel-form">Cancel</button>
  </div>
</form>
<form id="cancel-form" method="get" action="/servers"></form>
% include('footer.tpl')
