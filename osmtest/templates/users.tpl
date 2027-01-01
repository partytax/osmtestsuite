% include('header.tpl')
<h1>Users</h1>
<p>Browse each user's public test list.</p>
% if directory:
<table>
  <thead><tr><th scope="col">Username</th><th scope="col">Tests</th></tr></thead>
  <tbody>
  % for listed_user in directory:
    <tr>
      <td><a href="{{listed_user['profile_path']}}">{{listed_user['username']}}</a></td>
      <td>{{listed_user['test_count']}}</td>
    </tr>
  % end
  </tbody>
</table>
% else:
<p>No users have signed up yet.</p>
% end
% include('footer.tpl')
