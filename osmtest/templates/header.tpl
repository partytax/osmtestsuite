<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{title}} · OSM Test Suite</title>
  <link rel="stylesheet" href="/static/style.css?v=7">
</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/">OSM Test Suite</a>
    <nav aria-label="Main navigation">
      <a href="/users">Users</a>
      % if user:
        <a href="{{my_tests_path}}">My tests</a>
      % end
      % if user and user['is_admin']:
        <a href="/invites">Invites</a>
        <a href="/servers">Overpass servers</a>
      % end
      % if user:
        <span class="username">Signed in as {{user['username']}}</span>
        <form method="post" action="/logout" class="inline">
          <input type="hidden" name="_csrf" value="{{csrf}}">
          <button type="submit">Log out</button>
        </form>
      % else:
        <a href="/login">Log in</a>
      % end
    </nav>
  </div>
</header>
<main class="wrap">
% if notice:
  <p class="notice" role="status">{{notice}}</p>
% end
