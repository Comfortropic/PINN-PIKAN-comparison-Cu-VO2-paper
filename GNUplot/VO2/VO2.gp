set terminal qt size 1920, 1080
set multiplot layout 2,1
set grid
set key outside right

set title "VO2 Training: PINN vs PIKAN"
set ylabel "Loss / Value"

set arrow from 2000, graph 0 to 2000, graph 1 nohead lc rgb "green" dt 2

plot "VO2_0pinn.txt"   u 1:2 w l title "VO2 0% PINN", \
     "VO2_0pikan.txt"  u 1:2 w l title "VO2 0% PIKAN", \
     "VO2_5pinn.txt"   u 1:2 w l title "VO2 5% PINN", \
     "VO2_5pikan.txt"  u 1:2 w l title "VO2 5% PIKAN", \
     "VO2_15pinn.txt"  u 1:2 w l title "VO2 15% PINN", \
     "VO2_15pikan.txt" u 1:2 w l title "VO2 15% PIKAN", \


set title "Absolute Difference (PINN - PIKAN)"
set ylabel "Delta Value"
set xlabel "Iterations"

plot "< paste VO2_0pinn.txt VO2_0pikan.txt"   u 1:(abs($2-$4)) w l lw 1.5 title "Diff 0%", \
     "< paste VO2_5pinn.txt VO2_5pikan.txt"   u 1:(abs($2-$4)) w l lw 1.5 title "Diff 5%", \
     "< paste VO2_15pinn.txt VO2_15pikan.txt" u 1:(abs($2-$4)) w l lw 1.5 title "Diff 15%"

unset multiplot
pause -1
