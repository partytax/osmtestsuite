% include('header.tpl')
<h1>Invites</h1>
<p>Each invite code can create one account. Codes are shown only when created.</p>
% if new_code:
<div class="notice" role="status">
  <strong>Invite created.</strong> Copy this code now; it will not be shown again.
  <label for="new-invite-code">New invite code</label>
  <input id="new-invite-code" value="{{new_code}}" readonly autocomplete="off" onclick="this.select()">
</div>
% end
<form method="post" action="/invites">
  <input type="hidden" name="_csrf" value="{{csrf}}">
  <button type="submit">Create invite code</button>
</form>
% if invites:
<table>
  <thead><tr><th scope="col">Created</th><th scope="col">Status</th><th scope="col">Used by</th><th scope="col">Redeemed</th></tr></thead>
  <tbody>
  % for invite in invites:
    <tr>
      <td><time data-local datetime="{{invite['created_at']}}">{{invite['created_at']}}</time></td>
      <td>{{'Used' if invite['redeemed_at'] else 'Available'}}</td>
      <td>{{invite['redeemed_by_username'] or '—'}}</td>
      <td>
      % if invite['redeemed_at']:
        <time data-local datetime="{{invite['redeemed_at']}}">{{invite['redeemed_at']}}</time>
      % else:
        —
      % end
      </td>
    </tr>
  % end
  </tbody>
</table>
% else:
<p>No invite codes have been created.</p>
% end
% include('footer.tpl')
