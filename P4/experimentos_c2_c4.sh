#!/bin/bash
# =====================================================================================
#  P4 - experimentos_c2_c4.sh   (lo ejecuta quien tiene la GPU NVIDIA)
#  Saca todos los datos de las cuestiones 2 y 4 y los deja en la carpeta resultados/:
#   - Cuestión 2: bandwidthTest de 1 KB a 64 MB en saltos de 512 KB, con memoria paginable
#                 y fijada (pinned), para host->GPU, GPU->GPU y GPU->host (6 ficheros).
#   - Cuestión 4: vectorAdd con varios tamaños de vector y de hilos por bloque, 3 veces
#                 cada configuración (vectorAdd.txt).
#  Al final, si hay python3 con matplotlib, genera las gráficas y las tablas.
#
#  Uso: copiar este script (y procesar_resultados.py) en la carpeta que contiene
#       bandwidthTest/, vectorAdd/ y Common/, y ejecutar:
#           chmod +x experimentos_c2_c4.sh && ./experimentos_c2_c4.sh
# =====================================================================================

OUT="$(pwd)/resultados"
mkdir -p "$OUT"

# ------------------------------------------------------------------ cuestión 2
cd bandwidthTest || { echo "ERROR: no encuentro la carpeta bandwidthTest"; exit 1; }
make FILE=bandwidthTest > /dev/null || { echo "ERROR compilando bandwidthTest"; exit 1; }
RANGO="--mode=range --start=1024 --end=67108864 --increment=524288"
for mem in pageable pinned; do
	for dir in htod dtod dtoh; do
		echo "bandwidthTest: memoria $mem, $dir"
		./bandwidthTest --device=0 --memory=$mem $RANGO --$dir > "$OUT/bw_${mem}_${dir}.txt"
	done
done
make clean FILE=bandwidthTest > /dev/null
cd ..

# ------------------------------------------------------------------ cuestión 4
# tamaños de vector y hilos por bloque. 48 y 100 no son múltiplos del warp (32): sirven
# para el apartado 4d
TAMS="100000 1000000 10000000 50000000"
HILOS="16 32 48 64 100 128 256 512 1024"
REPS=3
cd vectorAdd || { echo "ERROR: no encuentro la carpeta vectorAdd"; exit 1; }
make FILE=vectorAdd > /dev/null || { echo "ERROR compilando vectorAdd"; exit 1; }
rm -f "$OUT/vectorAdd.txt"
for rep in $(seq $REPS); do
	for n in $TAMS; do
		for t in $HILOS; do
			echo "vectorAdd: rep=$rep nelem=$n tpb=$t"
			./vectorAdd --nelem=$n --tpb=$t >> "$OUT/vectorAdd.txt"
		done
	done
done
make clean FILE=vectorAdd > /dev/null
cd ..

echo
echo "Salidas guardadas en $OUT"
if [ -f procesar_resultados.py ] && python3 -c "import matplotlib" 2> /dev/null; then
	python3 procesar_resultados.py "$OUT"
else
	echo "Para las gráficas y tablas: python3 procesar_resultados.py resultados"
fi
