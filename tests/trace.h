/* Build a frontend harness with -DSLOT_TRACE to print a fingerprint of every
   screen shown and every byte written to the card. Two builds that print the
   same line behaved the same throughout the run. */
#ifdef SLOT_TRACE
static unsigned long long trace_screens=1469598103934665603ULL,trace_files=1469598103934665603ULL;
static void trace_add(unsigned long long *hash,const void *data,unsigned length)
{
    const unsigned char *byte=data;
    while(length--)*hash=(*hash^*byte++)*1099511628211ULL;
}
/* The order of lines within one write is not behaviour: settings are read by name. */
static void trace_lines(const void *data,unsigned length)
{
    const unsigned char *byte=data;unsigned long long sum=0,line=1469598103934665603ULL;
    unsigned i;
    for(i=0;i<length;i++){
        line=(line^byte[i])*1099511628211ULL;
        if(byte[i]=='\n' || i+1==length){sum+=line;line=1469598103934665603ULL;}
    }
    trace_add(&trace_files,&sum,sizeof(sum));
}
__attribute__((destructor)) static void trace_print(void)
{printf("TRACE screens=%016llx files=%016llx\n",trace_screens,trace_files);fflush(stdout);}
#define TRACE_SCREEN(pixels) trace_add(&trace_screens,(pixels),240*160*2)
#define TRACE_WRITE(data,length) trace_lines((data),(length))
#else
#define TRACE_SCREEN(pixels)
#define TRACE_WRITE(data,length)
#endif
