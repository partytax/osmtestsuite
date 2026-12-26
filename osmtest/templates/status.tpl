% if result == 'Pass':
<span class="status pass" title="Pass"><span aria-hidden="true">✓</span> Pass</span>
% elif result == 'Fail':
<span class="status fail" title="Fail"><span aria-hidden="true">×</span> Fail</span>
% elif result == 'Error':
<span class="status error" title="Error"><span aria-hidden="true">💥</span> Error</span>
% else:
<span class="status never">Not run</span>
% end
