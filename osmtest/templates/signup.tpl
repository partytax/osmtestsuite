% include('header.tpl')
<h1>Sign up</h1>
<p>An invite code is required. Ask an administrator for a code.</p>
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
<form method="post" action="/signup" class="stacked narrow">
  <input type="hidden" name="_csrf" value="{{csrf}}">
  <label for="username">Username</label>
  <input id="username" name="username" value="{{username}}" required maxlength="100" pattern="[a-z0-9_-]+" autocomplete="username" autofocus>
  <p class="help">Lowercase letters, digits, hyphens, and underscores only.</p>
  <label for="password">Password</label>
  <input id="password" name="password" type="password" required minlength="12" maxlength="1024" autocomplete="new-password">
  <p class="help">At least 12 characters.</p>
  <label for="invite-code">Invite code</label>
  <input id="invite-code" name="invite_code" value="{{invite_code}}" required autocomplete="off">
  <button type="submit">Create account</button>
</form>
<p>Already have an account? <a href="/login">Log in</a>.</p>
% include('footer.tpl')
