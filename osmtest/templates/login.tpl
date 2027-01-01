% include('header.tpl')
<h1>Log in</h1>
<p>Reads are public. Log in to create tests or change servers.</p>
% if error:
  <div class="errors" role="alert">{{error}}</div>
% end
<form method="post" action="/login" class="stacked narrow">
  <input type="hidden" name="_csrf" value="{{csrf}}">
  <input type="hidden" name="next" value="{{next_path}}">
  <label for="username">Username</label>
  <input id="username" name="username" value="{{username}}" required autocomplete="username" autofocus>
  <label for="password">Password</label>
  <input id="password" name="password" type="password" required autocomplete="current-password">
  <button type="submit">Log in</button>
</form>
<p>Have an invite code? <a href="/signup">Create an account</a>.</p>
% include('footer.tpl')
