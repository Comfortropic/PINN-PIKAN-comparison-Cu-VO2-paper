set terminal qt size 1920, 1080
set multiplot layout 2,1

set title "Cu Training: PINN vs PIKAN"
set grid
set key outside right
set ylabel "Loss / Value"

set arrow from 2000, graph 0 to 2000, graph 1 nohead lc rgb "green" dt 2

plot "cu0pinn.txt"   u 1:2 w l title "0% PINN", \
     "cu0pikan.txt"  u 1:2 w l title "0% PIKAN", \
     "cu5pinn.txt"   u 1:2 w l title "5% PINN", \
     "cu5pikan.txt"  u 1:2 w l title "5% PIKAN", \
     "cu15pinn.txt"  u 1:2 w l title "15% PINN", \
     "cu15pikan.txt" u 1:2 w l title "15% PIKAN", \

set title "Absolute Difference (PINN - PIKAN)"
set ylabel "Delta Value"
set xlabel "Iterations"

plot "< paste cu0pinn.txt cu0pikan.txt"   u 1:(abs($2-$4)) w l lw 1.5 title "Diff 0%", \
     "< paste cu5pinn.txt cu5pikan.txt"   u 1:(abs($2-$4)) w l lw 1.5 title "Diff 5%", \
     "< paste cu15pinn.txt cu15pikan.txt" u 1:(abs($2-$4)) w l lw 1.5 title "Diff 15%"

unset multiplot
pause -1
