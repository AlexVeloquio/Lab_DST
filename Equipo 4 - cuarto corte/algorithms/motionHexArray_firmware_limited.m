%% SOFIA — Review 3: geometry replay with firmware command/pulse limits
% Reproduces the 16 origins and target trajectory from
% motionHexArray_Corte1_corrected.m without modifying that original file.
% Applies the accepted target envelope from SOFIA_Trapezoidal_Corregido.ino.
% NOTE: firmware rejects invalid commands; the clipping below is a numerical
% feasibility projection, not a claim that real firmware clips commands.
clear; clc;
hex_pitch = 0.12;
vy = hex_pitch*sqrt(3)/2;
xy = [0.5 1.5 2.5 3.5; 0 1 2 3; 0.5 1.5 2.5 3.5; 0 1 2 3] * hex_pitch;
positions = zeros(16,3);
for row=1:4
    i=(row-1)*4+(1:4);
    positions(i,1) = xy(row,:)';
    positions(i,2) = (row+0)*vy;
end
positions(:,1:3) = positions(:,1:3)-mean(positions(:,1:3),1);
t = 0:0.4:25; % 63 frames, 0 ... 24.8 seconds
qLimit=20;
center_us=[1675 1780]; us_per_deg=[11.6667 11.6667];
min_us=[800 800]; max_us=[2000 2000];
lo = max([-qLimit -qLimit], (min_us-center_us)./us_per_deg);
hi = min([qLimit qLimit], (max_us-center_us)./us_per_deg);
S = numel(t)*16;
error_deg=zeros(16,numel(t)); sat1=false(16,numel(t)); sat2=sat1;
q1_raw=zeros(16,numel(t)); q2_raw=q1_raw;
for f=1:numel(t)
    p=[0.15*cos(0.3*t(f));0.15*sin(0.3*t(f));0.40];
    for i=1:16
        d=p-positions(i,:)'; u=d/norm(d);
        raw2=asind(max(-1,min(1,u(1))));
        raw1=atan2d(-u(2),u(3));
        q1_raw(i,f)=raw1; q2_raw(i,f)=raw2;
        sat1(i,f)=(raw1<lo(1))||(raw1>hi(1));
        sat2(i,f)=(raw2<lo(2))||(raw2>hi(2));
        q1=max(lo(1),min(hi(1),raw1));
        q2=max(lo(2),min(hi(2),raw2));
        b=deg2rad(q2);a=deg2rad(q1);
        actual=[sin(b); -cos(b)*sin(a); cos(b)*cos(a)];
        error_deg(i,f)=acosd(max(-1,min(1,dot(u,actual))));
    end
end
anysat=sat1|sat2;
[peak,idx]=max(error_deg(:)); [worst_mod,worst_fr]=ind2sub(size(error_deg),idx);
fprintf('Range q1 [%.5f %.5f], q2 [%.5f %.5f] deg\n',lo(1),hi(1),lo(2),hi(2));
fprintf('Limit-violating states: %d/%d (%.5f%%)\n',nnz(anysat),S,100*nnz(anysat)/S);
fprintf('q1 violations %d; q2 violations %d; frames with violation %d/%d\n',nnz(sat1),nnz(sat2),nnz(any(anysat,1)),numel(t));
fprintf('Mean %.6f deg; RMSE %.6f deg; Max %.6f deg (module %d, frame %d, time %.1f s)\n', ...
    mean(error_deg(:)),sqrt(mean(error_deg(:).^2)),peak,worst_mod,worst_fr,t(worst_fr));
figure; plot(t,mean(error_deg,1),'LineWidth',1.3); hold on;
plot(t,max(error_deg,[],1),'LineWidth',1.3);
grid on; xlabel('Time (s)'); ylabel('Pointing error (deg)');
legend('Mean over 16 modules','Maximum over 16 modules','Location','best');
% Original baseline is retained in motionHexArray_Corte1_corrected.m.
