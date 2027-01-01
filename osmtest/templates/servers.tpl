% include('header.tpl')
<div class="page-heading">
  <div>
    <h1>Overpass servers</h1>
    <p>One randomly selected shared server receives each query. There are no retries.</p>
  </div>
  % if user:
    <form method="get" action="/servers/new">
      <button type="submit">Add a server</button>
    </form>
  % end
</div>
% if endpoints:
<table>
  <thead><tr><th scope="col">Name</th><th scope="col">URL</th><th scope="col">Actions</th></tr></thead>
  <tbody>
  % for endpoint in endpoints:
    <tr>
      <td>{{endpoint['name']}}</td>
      <td><code>{{endpoint['url']}}</code></td>
      <td>
      % if user:
        <div class="controls">
          <form method="get" action="/servers/{{endpoint['id']}}/edit" class="inline">
            <button type="submit">Edit</button>
          </form>
          <form method="post" action="/servers/{{endpoint['id']}}/delete" class="inline" onsubmit="return confirm('Delete this shared Overpass server?');">
            <input type="hidden" name="_csrf" value="{{csrf}}">
            <button type="submit" class="danger">Delete</button>
          </form>
        </div>
      % else:
        Log in to manage
      % end
      </td>
    </tr>
  % end
  </tbody>
</table>
% else:
<p>No Overpass servers are configured. Every run will finish with an Error result.</p>
% end
% include('footer.tpl')
