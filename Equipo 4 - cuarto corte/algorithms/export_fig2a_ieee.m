%% SOFIA — Re-export of Fig. 2(a) at printed size (review R1.1, Corte 3)
% The original nominal-microtest summary graph was exported at screen size and
% its axes/legend were unreadable once scaled to 0.47\textwidth (3.37 in).
% This script draws the SAME four series from the SAME data and exports a
% vector PDF created at its final printed width, with every text >= 8 pt.
%
% Usage (MATLAB, inside algorithms/):
%   1) run motionHexArray_Corte1_corrected.m   % leaves angle_error and t
%   2) run export_fig2a_ieee.m
% Output: ../figures/angular_error_summary_ieee.pdf
% The manuscript picks this file automatically when it exists; otherwise it
% falls back to the original angular_error_summary.png.
%
% No data are changed: mean, maximum and standard deviation are computed per
% frame from angle_error (16 x 63, deg) exactly as in the original plot.

if ~exist('angle_error','var') || ~exist('t','var')
    error('Run motionHexArray_Corte1_corrected.m first (needs angle_error and t).');
end

mean_f = mean(angle_error, 1);
max_f  = max(angle_error, [], 1);
std_f  = std(angle_error, 0, 1);
[~, worst] = max(mean(angle_error, 2));   % most demanding module (largest mean error)

W = 3.37; H = 1.6;                        % inches, final printed size
fig = figure('Units','inches','Position',[1 1 W H],'Color','w');
ax = axes(fig); hold(ax,'on'); grid(ax,'on'); box(ax,'on');
s = 1e6;                                  % plot in micro-degrees for clean ticks
plot(ax, t, s*mean_f, '-o', 'LineWidth',0.9, 'MarkerSize',2.5);
plot(ax, t, s*max_f,  '-o', 'LineWidth',0.9, 'MarkerSize',2.5);
plot(ax, t, s*std_f,  '-o', 'LineWidth',0.9, 'MarkerSize',2.5);
plot(ax, t, s*angle_error(worst,:), '-o', 'LineWidth',0.9, 'MarkerSize',2.5);
xlabel(ax, 'Simulation time (s)');
ylabel(ax, 'e_\theta (10^{-6} deg)');
xlim(ax, [0 t(end)]); ylim(ax, [0 2.4]);
legend(ax, {'Mean','Maximum','Std. dev.',sprintf('Module %d',worst)}, ...
    'Orientation','horizontal','NumColumns',2,'Location','north','Box','off');
set(ax, 'FontName','Times', 'FontSize',8, 'LineWidth',0.5);
set(findall(fig,'-property','FontSize'), 'FontSize', 8);

exportgraphics(fig, fullfile('..','figures','angular_error_summary_ieee.pdf'), ...
    'ContentType','vector');
fprintf('Exported ../figures/angular_error_summary_ieee.pdf (%.2f x %.2f in, 8 pt).\n', W, H);
fprintf('Check: overall mean = %.3e deg, max = %.4e deg (manuscript: 2.79e-7 / 1.708e-6).\n', ...
    mean(angle_error(:)), max(angle_error(:)));
